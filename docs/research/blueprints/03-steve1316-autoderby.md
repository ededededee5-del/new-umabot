# Blueprint 03: steve1316 (uma-android-automation + cv library) and NateScarlet/auto-derby

Written 2026-11-12 for the master prompt (`docs/MASTER_PROMPT.md` §4 rows for these two repos). Read-only study; nothing was run.
Training, event-choice, race and skill *decision* logic is already in `docs/research/logic-survey/01-training.md` (§E3 steve1316,
§E5 auto-derby), `02-events-races-skills.md` (§1.1, §2.1) and `04-unity-trackblazer.md` (§2.6, §3.3 auto-derby Aoharu/Climax).
This file covers perception, screen handling, recovery, flows outside Career, plugins, logging and what to take.

**Labels.** FACT = read in the code at the cited line. OPINION = my judgement for Umabot.

**Path prefixes.**

| Prefix | Path under `C:\Users\edede\uma_ref\A\` | Licence / platform |
|---|---|---|
| `ST\`, `STU\`, `HIW` | `steve1316__uma-android-automation\` + `android\app\src\main\java\com\steve1316\uma_android_automation\`, + `src\` (RN UI, data), + `HOW_IT_WORKS.md` (2026-08-26) | GPL-3.0; Global, Android 1080 px wide |
| `CV\` | `steve1316__android-cv-automation-library\app\src\main\java\com\steve1316\automation_library\` | GPL-3.0 |
| `ND\`, `NP\`, `NS\` | `NateScarlet__auto-derby\` + `auto_derby\`, `plugins\`, `scripts\` (v1.28.3, last commit 2024-12-27) | MIT; JP, DMM PC + ADB |

Licence rule (CLAUDE.md, master prompt §3): steve1316 is **ideas only**. auto-derby code may be adapted with a comment naming
`NateScarlet/auto-derby` and the file.

---

## 1. steve1316

### 1.1 Template matching and scale "calibration" (FACT)

- **Method.** OpenCV `TM_CCOEFF_NORMED` on grayscale source and template (`CV\utils\ImageUtils.kt:61, 314-319`). Default
  confidence 0.8 for single and match-all (`:75-76`); per-template override via `Template(path, region, confidence)`
  (`ST\components\Components.kt:75`). Setting `templateMatchConfidence` 0.8 (`STU\context\BotStateContext.tsx:568`).
- **Where templates live.** PNGs in the APK assets, `assets/images/components/<kind>/<name>.png` (379 files: `button/`,
  `icon/`, `label/`, `dialog/` ...) plus digit glyphs `0.png`..`9.png`, `_mini`, `_mini_bold` at `assets/images/`. Loaded by
  `Template.getBitmap` with prefix `images/` (`ST\utils\CustomImageUtils.kt:386`, `Components.kt:87-89`). Templates are cut at
  **1080 px width**; 1080-wide screens use scale 1.0 (`CV\utils\ImageUtils.kt:85, 240-275`).
- **How scale is chosen. There is no runtime auto-calibration.** The scale list is picked from the *device class*
  (`ImageUtils.kt:85-107, 246-275`): 1080-wide 16:9 → `1.0`; 1080-wide taller → `1.0, 0.96` ("UI renders ~4% smaller",
  `:106-107`); 720-wide → 0.50–0.70 step 0.01; tablet → 1.00–2.00; anything else → 0.50–3.00 step 0.01 (251 passes);
  user `customScale ≠ 1.0` → `s-0.02 … s+0.04`. The first scale that clears the threshold wins and returns early; on a miss it keeps the best candidate over all scales and
  saves one annotated image (`:330-358`). Optional YOLO (ONNX, conf 0.8) only reads stat-gain digits (`ST\utils\YoloDetector.kt:65`).
- **Manual calibration tools.** (a) `startTemplateMatchingTest` sweeps scale 0.5→3.0 step 0.1 × confidence 0.6→1.0 step 0.1
  for a set of templates and reports what works (`:170-213`). (b) `findImage(testMode=true)` starts at scale 0.20 and adds
  0.01 until a hit, then recommends `s+0.01..s+0.04` (`:959-1010`). The user copies the number into
  `templateMatchCustomScale` (`CustomImageUtils.kt:254`). The README tells users to force 1080p if possible.
- **Coordinates.** Hard-coded offsets are measured on a 1080×1920 baseline and scaled by `displayWidth/1080`
  (`CV\utils\ImageUtils.kt:728-741`). `ST\utils\ScreenLayout.kt:8-130` adds **edge anchors**: on a taller screen the game does
  not resize UI, it moves it, so a coordinate is tagged `TOP`, `CENTER` (moves half the extra height) or `BOTTOM` (moves all of
  it), plus a measured black cutout band (`detectTopInset`, `:113-130`).
- **Regions.** Named search regions (top half, bottom quarter, right third...) recomputed from screen size
  (`Components.kt:22-60`). Crops for OCR are offsets from a found anchor template, e.g. event title = Energy label +
  (-125, +116), size 645×65 (`CustomImageUtils.kt:612-621`).
- **Disabled buttons:** crop darker than the template (luminance compare, `Components.kt:133, 392`).
- **Re-identifying list rows without OCR.** `CropMemory` keeps grayscale crops of rows already read; a new crop is the same
  row if correlation ≥ 0.95 and ≤ 10 pixels differ by > 80 grey levels (a ○ vs ◎ skill differs by far more)
  (`ST\utils\CropMemory.kt:10-20, 49-80`).

### 1.2 Event text: Tesseract + string similarity (FACT)

1. Detect the event screen by template (`IconTrainingEventHorseshoe`, HIW §8.1).
2. Crop the title box relative to the Energy label; shift right 70 px if an "event title spacer" icon is present
   (`CustomImageUtils.kt:608-638`).
3. Grayscale → `THRESH_BINARY` at `ocrThreshold + increment` (default 230) (`:640-650`; default `BotStateContext.tsx:567`).
4. Tesseract, `eng.traineddata`, `PSM_SINGLE_BLOCK` for text; a second digits-only instance (whitelist `0-9`,
   `PSM_SINGLE_LINE`) for numbers (`CV\utils\ImageUtils.kt:1260-1266`).
5. Clean: strip chain arrows `(❯)`, `(❯❯)`, all spaces and newlines (`ST\bot\TrainingEventRecognizer.kt:321-326`).
6. **Special-event patterns first** (substring hits restrict the search to one event, `:169-181`), then **Jaro-Winkler**
   (`net.ricecode.similarity`, `:98`) against scenario events, then character, then support events (`:186-290`); results
   cached per OCR string (`:155-159`).
7. **Retry loop:** if best similarity < `ocrConfidence` (default **0.90**, `BotStateContext.tsx:448`; `:89`) and auto-retry
   is on (default true), raise the binarisation threshold by **+5** and OCR again, until the threshold passes 255
   (`:338-411`). Best result over all passes is kept.
8. Same Jaro-Winkler helper, threshold **0.8**, matches dialog titles and race names (`CV\utils\TextUtils.kt:54-76`).

Choice scoring and override priority are in logic-survey 02 §1.1 and HIW §8.2-8.3; not repeated.

### 1.3 Per-distance stat targets (FACT; cross-ref 01 §E3)

Defaults (`STU\context\BotStateContext.tsx:542-563`), scaled to 33% / 66% / 100% by year (`:539-540`):

| Distance | Spd | Sta | Pow | Guts | Wit |
|---|---|---|---|---|---|
| Sprint | 1200 | 450 | 900 | 500 | 1200 |
| Mile | 1200 | 650 | 1000 | 400 | 800 |
| Medium | 1200 | 800 | 900 | 400 | 600 |
| Long | 1200 | 1100 | 1000 | 500 | 600 |

OPINION: useful as starting presets only; they predate Global 2026 caps (Unity Wit 1800 etc., 01 §E3) and are not CM-track
specific. Umabot's CM mode should derive targets from the race sim (master prompt §9.2).

### 1.4 Fan farming and extra races (FACT)

The old "farm fans on days X" setting is gone. Extra races come only from (HIW §7.2): Force Racing, a fan/trophy requirement
satisfiable this turn, the **Smart Race Solver** (MILP via ojAlgo, beam-search fallback width 32; race value − cost + epithet
rewards − consecutive/summer penalties; caps `maxExtraRaces`, `maxConsecutiveRaces` 3; HIW §14.3), or Trackblazer's bypass.
Solver off = **no discretionary races**. Race rows: OCR name repaired (`300Om→3000m`), rejected if DB distance contradicts the
"(Long)" tag, ties broken by OCR'd fans; a loss marks the epithet dead and re-solves (HIW §7.3, §14.6). Retries: run-wide
pool 3 (Trackblazer 5) + per-race cap 1, waived for mandatory races (HIW §7.4).

### 1.5 Screen recognition and recovery (FACT)

- **Tick loop.** `process()` handles exactly one screen per call, in a fixed priority: dialogs → main screen → training event
  → mandatory race prep → racing → career end → scenario-specific → inheritance → misc checks / blind tap (HIW §3,
  `:115-160`). Each screen is recognised by one or two anchor templates.
- **Dialogs** are recognised generically: find a dialog **title-bar gradient** template, OCR the title with ML Kit,
  Jaro-Winkler it against a registry of ~60 known dialogs, then call that dialog's own `ok()/close()/cancel()`
  (`ST\components\Dialog.kt:118-247, 86-102`; names listed in `ST\bot\DialogHandler.kt:118+`). Unknown dialog titles are
  logged and left alone (`ST\bot\Campaign.kt:896`).
- **Loading** waits while "Connecting..."/"Now Loading" show (`ST\bot\Game.kt:155-165, 225-232`). **Connection errors:** OK up
  to 3 times, counter reset after 10 s quiet, then stop (`Game.kt:81-91`, `DialogHandler.kt:118-138`).
- **Misc checks** try Next → claw machine → leftover race → "not enough fans" → Back → Skip; a lone Cancel button must persist
  **5 consecutive ticks** before the bot stops as "warning popup" (`Campaign.kt:2249-2318`; HIW `:159-162`).
- **Stuck policy.** `RecoveryPolicy`: count consecutive ticks with no known screen; at **40** back out to the main screen once;
  if still lost after another 40, stop with a reason. A known screen or handled dialog resets the count
  (`ST\bot\RecoveryPolicy.kt:22-93`). It only arms after a user pause/resume (`Campaign.kt:2841-2866`).
- **After a resume, commit dialogs are closed, not confirmed** (rest, recreation, infirmary, race details, skill confirm,
  shop, use item ...), so the bot decides afresh (`RecoveryPolicy.kt:4-16, 100`; `DialogHandler.kt:107-115`).
- **Spending guard in Dailies:** "confirm_restore_rp", "daily_sale", "purchase_daily_race_ticket" are always declined
  (`ST\bot\dailies\Dailies.kt:54-55`).

### 1.6 Settings and presets (FACT)

One typed `Settings` object of categories (`training`, `trainingStatTarget`, `racing`, `trainingEvent`, `debug`, ...),
defaults in `STU\context\BotStateContext.tsx:~380-600`. A **profile** is `{id, name, settings: Partial<Settings>, timestamps}`
stored in SQLite (`STU\context\ProfileContext.tsx:7-13`); the active settings are `deepMerge(defaults, profile)` with a
versioned `applyMigrations` step (`STU\lib\settingsUtils.ts:9, 112`). Import shows a per-key diff preview before applying
(`STU\hooks\useSettingsFileManager.tsx:60+`). Character aptitude presets ship as data (`STU\data\characterPresets.json`).
Per-character/support/scenario event overrides are settings maps (`BotStateContext.tsx:499-501`).

### 1.7 Dailies flow (FACT; Global, closest thing to CM in this repo)

No Champions Meeting code (grep). Dailies (HIW §18): Team Trials vs the **weakest** opponent (lowest Team Rank badge,
`ST\bot\dailies\TeamTrials.kt:98-110`) until RP is 0 (skip if top bar reads 0, `:47`); Daily Races (hardest, Multi-Race);
Legend Race on the chosen legend or the first still showing "to Star Unlock" (`DailyLegendRaces.kt:80-90`); Club, Missions,
Presents. Each part starts from Home, checks its own tickets, and a stuck part is logged failed and skipped.

---

## 2. auto-derby

### 2.1 Plugin architecture (FACT)

- A plugin is any `.py` in `plugins/` that calls `auto_derby.plugin.register(name, Plugin())`; `Plugin.install()` is the only
  method (`ND\plugin.py:18-21, 33-36`). `reload()` executes every file; only names passed with `-p` are installed
  (`:39-47, 62-69`; `ND\__main__.py`). Plugins can install other plugins (`NP\afk.py`).
- `install()` **replaces slots on a global `config` class** (`ND\_config.py:60-155`), then `config.apply()` pushes them into
  module globals (`:157-196`). Overridable slots:

  | Kind | Slots |
  |---|---|
  | Classes (subclass and swap) | `single_mode_race_class`, `_training_class`, `_training_partner_class`, `_context_class`, `_go_out_option_class`, `_item_class` (`:110-124`) |
  | Score functions | `single_mode_rest_score`, `_summer_rest_score`, `_health_care_score` (`:116-118`) |
  | Policies | `single_mode_ignore_training_commands`, `single_mode_should_retry_race`, `pause_if_race_order_gt` (5), target facility levels (`:91, 119-127`) |
  | Event hooks | `on_limited_sale`, `on_single_mode_live`, `on_single_mode_command`, `on_single_mode_race_result`, `on_single_mode_crane_game`, `on_single_mode_end` (`:137-150`) |
  | Infra | `client` factory, OCR/event/item prompt toggles, data/log paths (env vars `AUTO_DERBY_*`) |

- Typical plugin: a per-race rule table `{race name: {turn: BAN | LESS(-5) | MORE(+5) | PICK(+100)}}` applied in a
  `Race.score` subclass (`NP\example_smart_falcon.py:23-70`; generated by a web "plugin generator"). `fast_fail.py` zeroes
  every score to end a career fast (`:52-104`). `race_campaign.py` adds date-windowed, once-per-day race bonuses using the
  race-result log.

OPINION: the *surface* (score classes + named hooks) is right; the *mechanism* (global mutable class, monkey-patching,
order-dependent installs) is fragile. Umabot should keep a typed `ScenarioPolicy` interface with explicit hooks (steve1316's
hook table, HIW §4.3: `onBeforeMainScreenUpdate`, `onMainScreenEntry`, `onScheduledRacePrepScreen`, `handleRaceEventFallback`,
`resetDailyFlags`, `gatherDecisionSettings`) and expose auto-derby-style **data overrides** (per-race BAN/LESS/MORE/PICK,
per-event choice) as preset YAML, not code.

### 2.2 Single-race scoring model (FACT; formula already in 02 §2.1)

`ND\single_mode\race\race_score.py:35-136`: `fan_score + stat + 0.5·SP + not_winning(1.5·turn) + scenario − consecutive(2→0,
3→5, 4→25, 5→50) − fail(order 5→0, 6→5, 12→15) − 10 per distance/surface aptitude below B`. Inputs: estimated finish
(`race.estimate_order`, a stat-vs-expected-curve model with master.mdb aptitude multipliers, `running_style_score.py`,
cached per context, `race.py:302-308`), fan table per finish (`fan_counts`), grade, scenario grade points/shop coins, the
trainee's fans vs an expected-fans curve (turn 18→1000 … 71→120000), speed. Availability: month/half/year, maiden status,
min fan count (`race.py:313-327`). Retry default: always in year 4, else if the finish was worse than estimated
(`ND\single_mode\commands\globals.py:28-29`). Before a race estimated worse than 5th it **pauses for the human**
(`commands\race.py:118-122`). JP-only: fan curve, reward table, JP race names.

### 2.3 Non-career jobs (FACT)

Jobs are CLI names → functions (`ND\__main__.py:29-37`): `nurturing`, `team_race`, `champions_meeting`, `legend_race`,
`daily_race_money`, `daily_race_sp`, `roulette_derby`. All except nurturing are the same shape: **wait for any of N
templates, act on which one matched, loop.**

| Job | Templates watched | Decisions | Exit |
|---|---|---|---|
| **Champions Meeting** `jobs\champions_meeting.py:9-37` | connecting, retry, next, skip, race start/confirm, CM entry (enabled/disabled), CM confirm title, register, race, reward, legend-start | **None.** Taps whatever is shown. On the confirm dialog it waits 1 s and continues **only if the "using ticket" marker is present** (`:31-35`) | entry button disabled, or confirm without free ticket → `exit(0)` |
| **Team race** `jobs\team_race.py:15-60` | as above + choose competitor, results, win/lose/draw, high score, limited sale, RP not enough | Opponent: the one with a **"granted reward" badge** (blur-difference test on 3 fixed boxes, `scenes\team_race\competitor_menu.py:17-56`), then eat a Pleasing Parfait; else option index 1 (middle) | "RP not enough" |
| **Legend race** `jobs\legend_race.py:7-31` | race/start/confirm, skip, rewards | none (legend preselected) | "collect all reward" tapped |
| **Daily race** `jobs\daily_race.py:9-47` | race list, chosen race (Moonlight/Jupiter), results 1-10, race again | tap first "reward clear" row by position (`:41-45`) | "ticket not enough" |

- Team/legend/daily jobs call `config.on_limited_sale()` when the limited shop pops up; default is a **terminal pause**
  (`_config.py:137-140`).
- **Limited shop policies** (`ND\limited_sale.py:9-45`, plugins `limited_sale_buy_first_3|buy_everything|ignore`): buy the
  top N "Exchange" rows (tap Exchange → confirm → wait connecting → close, swipe 40 px and tap to kill inertia), or press
  Cancel. JP-era; the code does **not** read the price currency.
- **CM team building, league choice, round tracking: absent.** The user registers the team in-game first.
- **Career team races** (Aoharu = Global Unity Cup) do choose: try up to 3 opponents, pick the first whose confirm screen shows
  ≥ 3 ◎/○ prediction marks across the 5 race types (`ND\jobs\nurturing.py:254-280`;
  `scenes\single_mode\aoharu_battle_confirm.py:15-45` template-matches mark icons in fixed boxes). Cross-ref 04 §2.6.

### 2.4 Screen detection (FACT)

- **Templates only, single scale.** Every screenshot is resized to **540 px wide** (`ND\template.py:19, 138-147`) and matched
  with `TM_CCOEFF_NORMED`, default threshold **0.9** (`:81-92, 158`). Templates are cut at 540 width (DMM window forced to
  540×960, `ND\clients\dmm.py:48-53`). All coordinates are written in 540-wide units and scaled by `ResizeProxy`
  (`ND\mathtools.py:46-61`).
- **Position masks.** `name.pos.png` is a binary mask of where the template may match (`template.py:94-95, 150-157`); built by
  `NS\capture_template_position.py` from a real screenshot. Cheap and kills false positives.
- **Lightness check** rejects a correlation hit whose min/max brightness differs from the template (greyed button vs active)
  (`template.py:97-122`).
- **Multi-match**: after each hit the area is masked out so `match()` yields every instance (`:166-185`).
- **Stable waits.** `wait_tap_image` taps only once two consecutive frames give the same position; `wait_image_stable`
  waits until position is unchanged for 1 s (`ND\action.py:53-71, 116-127`).
- **Dispatch table.** Nurturing maps templates → handlers; the scenario starts `SCENARIO_UNKNOWN` and the first
  scenario-only template seen sets it (`jobs\nurturing.py:301-330`). `Scene.enter()` logs `enter: A -> B` (`scenes\scene.py:33-43`).
- **OCR is home-made:** Otsu binarise, split glyphs by contours, perceptual-hash each glyph, look it up in a labelled CSV
  (similarity > 0.8) via a VP-tree, else **prompt the human** to label it (`ND\ocr.py:82-131, 179-202`). Events are not read
  at all: the binarised event screen is MD5-hashed and the remembered choice replayed, else prompt, or option 1 when prompts
  are off (`ND\single_mode\event.py:94-137`).
- **Unknown screens: no handling.** `wait_image` has `timeout=inf` (`action.py:39-50`); the bot just waits. Only command-scene
  recognition retries (10 × 1 s, `scenes\single_mode\command.py:86, 184-204`; `action.run_with_retry` `:77-84`).

### 2.5 Debug artifacts (FACT)

- **Log service protocol**: `text(msg, level)` and `image(caption, image, level, layers={name: image})`
  (`ND\services\log.py:21-34`); multiplexed to Python logging and a web viewer (`__main__.py`).
- **Web log** (`ND\infrastructure\web_log_service.py`): JSONL lines `{ts, lv, t, source: "module:line", msg}`; images inline
  as data-URL when small, else saved **content-addressed** `md5[0]/md5[1:3]/md5[3:].png`; `layers` attach intermediate images
  (binarised, mask, diff) to one log entry (`:131-188`).
- **Last screenshot** atomically overwritten on every capture if `AUTO_DERBY_LAST_SCREENSHOT_SAVE_PATH` is set
  (`ND\infrastructure\client_device_service.py:39-52`) — the file users attach to issues and feed to
  `capture_template_position.py`.
- Rotating file log rolled over at start, traceback on crash (`__main__.py:120-143`). **Replay device** `ImageDeviceService`
  runs recognisers on saved screenshots for snapshot tests (`ND\_test.py:19-37`).
- Run records: race results appended as JSONL with full context (`single_mode\race\race_result.py:61-87`); `is_current()`
  decides whether a record belongs to the running career because date/fans/aptitudes never decrease (`:89-130`).
  **Bug (FACT):** pruning passes `now - timedelta(days=-90)` = now + 90 days, so it deletes *every* record (`:76`), and
  records use `utcnow()` while the cutoff uses local `now()`.

### 2.6 Windows input/capture (FACT; directly relevant to Steam)

`FindWindow("UnityWndClass", "umamusume")` (`clients\dmm.py:28`); capture by `PrintWindow(PW_CLIENT_ONLY|PW_RENDERFULLCONTENT)`
so the window may be covered (`window.py:223-248`), fallback `ImageGrab` while topmost (`:184-195`). Click = topmost, move the
**real cursor**, click, restore cursor and foreground (`:148-154`); random point in the rect (`client_device_service.py:20-23`);
needs admin (`dmm.py:49-50`).

---

## 3. Running unattended, retries, logging (FACT unless marked)

| Concern | steve1316 | auto-derby |
|---|---|---|
| Unknown screen | 40-tick stuck counter → back out → stop (`RecoveryPolicy.kt`) | waits forever |
| Loading / connecting | explicit wait loop (`Game.kt:155-165`) | `CONNECTING` template → no-op, loop |
| Connection error | 3 OKs per 10 s window, then stop | `RETRY_BUTTON` tapped forever |
| Crash / game restart | none found (no relaunch code, grep) | asks to launch DMM once at start only |
| Pause / resume | `BotHold` with checkpoints + watchdog that interrupts blocking waits (`CV\utils\BotHold.kt:72, 209-229`) | terminal pause with sound |
| Human prompts | none in a run | OCR / event / item prompts, race-order pause; `afk` plugin turns them off (`NP\afk.py`) |
| Race retries | budgeted pool + per-race cap | `should_retry_race` hook |
| Per-turn reasoning log | **Decision Tracer** block: state, settings snapshot, chosen action + reason, rejected alternatives, training runner-ups, items (`ST\bot\DecisionTracer.kt:242-271`; HIW §16) | `score: x.xx command; items` per candidate (`nurturing.py:150-154`) |
| Run record | `RunAnalytics`: per-turn stats/energy/mood/fans/SP/action/gains/fail%, per-race grade/fans/won; JSON snapshot after each turn; resumes a matching saved run (HIW §17.2) | race-result JSONL |
| Debug images | `DebugCapture`: `NNNNN_HH-MM-SS-mmm_tag.jpg`, `[img #NNNNN]` appended to the log line, match box green/red with `score op threshold s=scale`, caps 1000 images / 150 MB, bundled with the log at run end (`CV\utils\DebugCapture.kt:1-40`; `ImageUtils.kt:353-358, 397-402`) | content-addressed images with layers |
| Notifications | Discord queue on stop reasons (`Campaign.kt:2266, 2306`) | none |

---

## 4. What Umabot should take, avoid, and reuse as data (OPINION)

### 4.1 Take (ideas from steve1316, GPL)

1. **Dialog registry by title OCR**: one generic title-bar detector + OCR + fuzzy match → a typed dialog object with its own
   ok/cancel/close. This is the cleanest place to hang the carat guard: every registered dialog declares whether it can cost
   carats; an unregistered dialog with a cost row → Cancel + pause + save frame.
2. **Close-don't-confirm after resume** for commit dialogs.
3. **Stuck policy as a tiny pure class** with outcomes KNOWN / DIALOG / MISC / BLIND and two thresholds. Umabot rule is
   stricter: unknown → stop and save frame, so use it only for known-transient screens (loading, animations) and set the
   limit by **time** (master prompt: ≤ 30 s) not ticks.
4. **Persistence counters** before acting on a scary single-frame match (Cancel must persist 5 ticks).
5. **Edge anchors** (TOP/CENTER/BOTTOM) for coordinates; on PC the right-hand side panel is a separate anchor region.
6. **CropMemory** for scrolling lists (skills, races): pixel identity instead of re-OCR, with the ○/◎ pixel-diff gate.
7. **OCR retry with stepped binarisation** and a minimum-similarity gate (0.90 events, 0.80 dialogs/races), plus
   special-event substring patterns before fuzzy search, and the `300Om→3000m` and distance-tag cross-checks.
8. **Decision Tracer + RunAnalytics** shapes for the run DB (master prompt §11-12): one row per turn with rejected
   alternatives and reasons.
9. **DebugCapture conventions**: numbered images referenced from log lines, annotated with score/threshold/scale, size caps,
   bundle on stop.
10. Dailies as **independent parts** each starting from Home, checking its own resource first, reporting Done/Skipped(reason)/
    Failed; a hard-coded list of spending dialogs that are always declined.
11. Profile = sparse overlay on typed defaults + migrations + import diff preview. Maps well onto the pywebview app's presets.

### 4.2 Take (code worth adapting from auto-derby, MIT, with attribution)

| What | File | Why |
|---|---|---|
| Normalise frame to a canonical width, single-scale match, `.pos.png` masks, lightness check, multi-match suppression | `ND\template.py:74-197` | Simpler and faster than scale sweeps once the viewport is known |
| `ResizeProxy` | `ND\mathtools.py:46-61` | Coordinate scaling |
| `wait_tap_image` stable-position tap, `wait_image_stable`, `match_image_until_disappear` | `ND\action.py:22-127` | Avoids tapping mid-animation; add timeouts |
| `PrintWindow` background capture + random point in rect | `ND\window.py:223-248`, `client_device_service.py:20-23` | Steam window capture fallback; verify it works on the Unity Steam build |
| Log service with image `layers`, content-addressed image store, `source` field | `ND\services\log.py`, `infrastructure\web_log_service.py:131-188` | Fits the desktop app's log pane |
| master.mdb race extraction SQL (fan sets per finish, grade points, course sets) | `NS\extract_single_mode_races.py:33-170` | Re-run on Global `master.mdb`, **read-only from a copy** (it opens the live file read-write) |
| Race-score skeleton and `estimate_order` caching | `ND\single_mode\race\race_score.py`, `race.py:302-308` | Starting point for §8 race utility; constants need Global re-fit |
| Per-race BAN/LESS/MORE/PICK override table | `NP\example_smart_falcon.py:23-70` | As data in presets |
| Template→handler dispatch with scenario auto-detection | `ND\jobs\nurturing.py:301-346` | Matches Umabot's screen registry |
| Team-race "granted reward" detector, Aoharu prediction-mark reader | `scenes\team_race\competitor_menu.py:17-56`, `aoharu_battle_confirm.py:15-45` | Opponent choice in Team Trials / Unity Cup; re-cut templates |

### 4.3 Avoid

- Scale sweeps of 0.50→3.00 per template (slow) and manual "custom scale" numbers; calibrate once from the viewport rect.
- Infinite waits (`timeout=inf`), tap-anything loops, and auto-derby's CM job design: it taps whatever button is visible,
  including confirm, with no knowledge of costs beyond one "ticket" marker.
- Human prompts in the run path (OCR labelling, event choice, race-order pause). Keep labelling as an offline `label` tool.
- Event recognition by MD5 of the screen (breaks on any pixel change); use title OCR + DB + Log-tab text (CLAUDE.md game facts).
- Global mutable config monkey-patching for plugins.
- Moving the real cursor and stealing foreground per click unless the Steam client ignores posted input (test first).
- auto-derby's prune bug; open master.mdb read-only from a copy.
- "Fallback to option 1" or "use previous value on OCR timeout" (steve1316 keeps stale stats after a 10 s OCR timeout,
  HIW §4.1): Umabot must stop instead.

### 4.4 Reusable as data

| Data | Source | Notes |
|---|---|---|
| Race calendar with Global English names, turn number, grade, track, distance, fans (`races.json`, 192 KB) | `STU\data\` | GPL repo; treat as a cross-check. Regenerate ours from master.mdb |
| Per-character mandatory career races (`character_objectives.json`) | `STU\data\` | Cross-check against master.mdb objectives |
| Epithets with matchers (`epithets.json`) | `STU\data\` | Hand-curated matcher grammar is the valuable part (idea) |
| Character/support/scenario event options (`characters.json`, `supports.json`, `scenarios.json`) | `STU\data\` | Event fallback table; we prefer the PC Log tab |
| JP race/fan/grade-point/coin tables, items, conditions | `ND\data\*.jsonl` | Schema only; JP values |
| Dialog title list (~60), aptitude presets | `ST\bot\DialogHandler.kt:118+`, `STU\data\characterPresets.json` | Checklist for our dialog registry; presets are in master.mdb |

### 4.5 JP-only or Android-only: re-verify on Global Steam

- **All auto-derby templates** (Japanese text, 540×960 DMM layout), coordinates, OCR glyph labels, event MD5s, race names, the
  expected-fans curve and reward table, Aoharu/Climax rules (Global names Unity Cup / Trackblazer).
- auto-derby CM/team/legend/daily flows: screen order and buttons differ on Global 2026 (CM league rules changed in 2026,
  master prompt §9.4); the "using ticket" confirm marker must be re-identified.
- Limited shop: which currency each row costs on Global. Until verified, treat every Exchange confirm as a potential carat
  spend and cancel unless the dialog shows a non-carat cost.
- Pleasing Parfait use in Team Trials (items may be spent per CLAUDE.md, but confirm it is not a carat purchase).
- steve1316 is Global but **Android portrait 1080×1920**; Steam PC adds the right-hand side panel and different scaling, so
  every template and offset must be re-cut on the PC client; the ~4% "tall screen" shrink has no PC equivalent.
- `PrintWindow` on the Steam Unity build, admin requirement, and whether background clicks work.

---

## 5. Short answers (OPINION)

- **CM:** neither repo has a real CM module (auto-derby: a button-tapper with one ticket check; steve1316: none). Umabot §9 is
  new work; reuse the wait-any-template loop (with timeouts), the free-ticket guard and the Dailies part structure.
- **Plugins/scenarios:** steve1316's hook table on a `Campaign` base with scenario subclasses is the model; auto-derby lists
  *what* users override (race/rest/outing scores, retry policy, end hooks) and shows per-race overrides as data.
- **Calibration:** neither auto-calibrates. Locate the viewport, resize to the 1920×1080 reference frame (design doc), match
  single-scale with region/pos masks; a one-off `calibrate` sweeps ±5% on anchor templates and stores the scale per window size.
