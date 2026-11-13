# Blueprint 01: Magody/Umaplay

Studied 2026-11-12, read-only, nothing run. Repo: `C:\Users\edede\uma_ref\A\Magody__Umaplay`. The clone is one commit (`b438842`, 2025-11-26, "Merge pull request #92"). It is older than the April 2026 archive that the master prompt mentions.

**Licence: none.** We take ideas only and copy no code (CLAUDE.md). The JSON data files carry no licence either, and most of them are scraped from GameTora (see section 5).

Labels:
- **FACT**: read in code, docs or model files, with a citation.
- **OPINION**: my judgement for Umabot.

Paths are relative to the repo root. Training decision logic is already covered in `docs/research/logic-survey/01-training.md` §E6 and is not repeated here.

---

## 1. Architecture

### 1.1 Package layout (FACT)

| Path | Role |
|---|---|
| `main.py` | Entry point. Starts the FastAPI config server thread, the hotkey loop (F2 career; F7/F8/F9 Team Trials, Daily Races, Roulette), and builds controller + OCR + YOLO on every start (`main.py:58-136`, `226-360`, `505-808`). |
| `core/controllers/` | `IController` base (`base.py`), plus `steam.py`, `android.py` (scrcpy), `bluestacks.py`, `adb.py`, `static_image.py`. |
| `core/perception/yolo/` | `IDetector`, plus local (Ultralytics) and remote (HTTP) engines. |
| `core/perception/ocr/` | PaddleOCR local and remote engines. |
| `core/perception/analyzers/` | Screen classifier, and HSV heuristics for the energy bar, friendship bar, hint badge, mood, race badge and support type. Template matchers live in `matching/`. |
| `core/perception/extractors/` | OCR readers for stats, turns, date, SP, goal and energy (`state.py`). |
| `core/perception/is_button_active.py` | Logistic-regression button-state classifier. |
| `core/perception/unity_cup_spirit_classifier.py` | TinyCNN for Unity Cup spirit colour. |
| `core/actions/` | Flows: `lobby.py`, `race.py`, `events.py`, `skills.py`, `claw.py`, `team_trials.py`, `daily_race.py`, `roulette.py`. |
| `core/actions/ura/`, `core/actions/unity_cup/` | Per-scenario agent, lobby, training_check (SV scoring) and training_policy (rule ladder). |
| `core/agent_scenario.py`, `core/agent_nav.py` | Career agent base class and the one-shot nav agent. |
| `core/utils/` | `waiter.py` (poll and click), `skill_memory.py`, `pal_memory.py`, `event_processor.py` (event catalog and retrieval), `skill_matching.py`, `race_index.py`, `date_uma.py`. |
| `server/` | `main.py` (config API + static web UI), `main_inference.py` (remote perception), `updater.py` (git pull). |
| `web/` | React + MUI + Zustand + Zod web UI served at `127.0.0.1:8000`. |
| `datasets/in_game/` | JSON catalogs (skills, races, events) and scrapers. |
| `models/` | `uma_ura.pt`, `uma_unity_cup.pt`, `uma_nav.pt`, `active_button_clf.joblib`, `unity_spirit_cnn.{pt,onnx}`. |
| `tests/` | About 28 test functions across 13 files, mostly parsers and policy. |

### 1.2 Main loop (FACT)

`AgentURA.run` (`core/actions/ura/agent.py:97-189`) works like this:
1. Sleep `delay` (0.4 s).
2. Grab a frame and run YOLO.
3. Run `classify_screen_ura(dets)`.
4. Dispatch on the screen name. Each flow then drives its own sub-loops through `Waiter.click_when`.

There is no screen graph and no expected-next-screen check. Synchronisation comes from polling for the next detection (`Waiter`, poll 0.25–0.5 s, timeout 4 s; `core/utils/waiter.py:21-50`) plus many fixed `sleep()` calls (28 in `race.py` alone).

### 1.3 Screen recognition (FACT)

No separate screen classifier exists. The screen is inferred from YOLO class counts using hand-written priority rules (`core/perception/analyzers/screen.py:30-159`):

| Screen | Rule |
|---|---|
| Event | ≥2 `event_choice` |
| Inspiration | `event_inspiration` |
| Raceday | `lobby_tazuna` + `race_race_day` |
| Training | exactly 5 `training_button` |
| LobbySummer | `lobby_tazuna` + `lobby_rest_summer`, no rest/recreation |
| Lobby | tazuna + infirmary + `lobby_skills` |
| FinalScreen | `lobby_skills` and ≤2 detections |
| ClawMachine | `button_claw_action` + `claw` |
| EventStale | 1 `event_choice` |
| RaceLobby | `button_change` + `race_badge` |
| Unknown | anything else |

Unity Cup adds KashimotoTeam, UnityCupRaceday and relaxed confidence gates (`screen.py:161-349`).

**Unknown screens are guessed at (FACT).** The handler clicks any green or white button whose OCR reads NEXT/OK/CLOSE/PROCEED/CANCEL, and forbids "complete", "career", "RACE" and "try again". It relaxes its threshold from 0.65 to 0.55 after 20 misses, then stops after `int(delay*100)` = 40 misses (`ura/agent.py:140-189`). The "click top of screen" fallback is dead code: `if self.patience > 10 == 0` is a chained comparison that is always False (`ura/agent.py:173`).

### 1.4 Steam PC capture and input (FACT unless marked)

- **Window.** Found by exact title `"Umamusume"` through pygetwindow (`core/controllers/steam.py:31-37`). `focus()` restores the window if minimised, then calls `SetForegroundWindow`, falling back to a minimise/restore trick (`steam.py:44-74`). It is called once at bot start and once at run start (`main.py:262`, `ura/agent.py:98`).
- **Capture.** `PIL.ImageGrab.grab(bbox=client rect in screen coords)` (`core/controllers/base.py:71-99`). The client rect comes from `ClientToScreen` + `GetClientRect` (`steam.py:78-103`). For Steam, YOLO only sees the **left half** of the client area (`steam.py:135-148`, `yolo/yolo_local.py:184-187`), which is the portrait game view.
  - This is a desktop screen copy (GDI), not window capture. The game must be visible and not covered.
  - Pillow's `ImageGrab.grab` only covers the primary monitor unless `all_screens=True`, which is never passed (library fact). That is the root of the README rule "works on the primary display only" (`README.md:80`).
  - No WGC/DXGI, mss or PrintWindow is used anywhere (grep).
- **Input.** pyautogui moves the **real cursor** and clicks in screen coordinates (`base.py:134-159`). Moves are "organic" (0.12–0.22 s), with jitter of 20–25% of the box's shorter side (`core/utils/geometry.py:65-68`). Scrolling uses `pyautogui.scroll` (`steam.py:105-132`). So the game must be in front, and the user cannot use the mouse while the bot runs. The ADB mode exists precisely "without hijacking your mouse" (`README.md:207`).
- **DPI.** Only the debug script calls `SetProcessDPIAware` (`debug_uma_windows.py:16-20`), not `main.py`. OPINION: with Windows display scaling ≠100%, the window coordinates and the click coordinates can disagree.
- **Hotkeys.** The `keyboard` library uses a global hook, which may need Administrator rights (`main.py:731-736`).
- **Colour.** HDR on the PC broke perception for one user (`docs/TODO.md:164`).

### 1.5 Client/server inference split (FACT)

`server/main_inference.py` is a FastAPI app with these endpoints:
- `/ocr`
- `/yolo`
- `/template-match`
- `/classify/spirit`
- `/health`

Images travel as base64 PNG in JSON, and responses carry a sha256 checksum (`main_inference.py:71-118`, `157-210`). The client swaps in `RemoteYOLOEngine`/`RemoteOCREngine` behind the same interfaces (`main.py:105-121`) with a 30 s HTTP timeout (`yolo_remote.py:57-70`). `requirements_client_only.txt` drops Torch and Paddle.

The reason it exists: running the game inside a VM, using the host GPU (`docs/README.virtual_machine.md`).

OPINION: Umabot runs on one laptop, so the split itself is not needed. The **interface seam** (detector/OCR behind a small protocol) is worth copying as an idea, because it makes replay and fixture tests easy.

---

## 2. Perception

### 2.1 YOLO models (FACT, read from the `.pt` zip with `unzip` + `pickletools.dis`; nothing unpickled or run)

| File | Arch | Classes | imgsz | Epochs / patience | Trained | Val mAP50 / 50-95 |
|---|---|---|---|---|---|---|
| `uma_ura.pt` (19 MB, fp16) | `yolo11s.yaml` | 44 | 832 | 200 / 20 | 2025-11-02 | 0.992 / 0.972 |
| `uma_unity_cup.pt` (40 MB) | `yolo11m.yaml` | 50 | 832 | 300 / 45 | 2025-11-19 | 0.994 / 0.973 |
| `uma_nav.pt` (19 MB) | `yolo11s.yaml` | 28 | 832 | 300 / 30 | 2025-11-12 | 0.986 / 0.983 |

Training setup:
- Ultralytics 8.3.192 with AdamW, lr0 5e-4 and batch 8.
- Images are trained at their own aspect ratio (`rect=True`). Mosaic, horizontal flip (`fliplr`) and hue jitter (`hsv_h`) are all 0, translate is 0.03, and randaugment and erasing 0.4 are on.
- **Each model is fine-tuned from the previous run's `best.pt`** (`model='runs/train_uma/base_20251026_1924/weights/best.pt'`).

Inference (FACT):
- Runtime is Ultralytics `YOLO(weights).predict()` in PyTorch, `.to("cuda:0")` when `USE_GPU` (`yolo_local.py:36-41`, `128-130`).
- Defaults are imgsz 832, conf 0.60 and IoU 0.45 (`core/settings.py:146-148`). Unity Cup uses "relaxed" gates down to 0.35 (`settings.py:149-156`).
- **No ONNX export of the YOLO models and no speed numbers anywhere** in the repo or notebooks. A TODO for v0.4.3 says "optimize CNN predicts with ONNX runtime for CPU" (`docs/TODO.md:175-176`).

Training data (FACT):
- "+300 labeled screenshots", labelled in Label Studio (`README.md:320-341`).
- Label Studio export → `prepare_uma_yolo_dataset.py`, which makes a stratified split (val 0.2, test 0) plus smoke and warmup subsets (`prepare_uma_yolo_dataset.py:1-30`).
- No training notebook or script for YOLO is in the repo. `README.train.md` and `collect_training_data.py` are referenced (`docs/ai/SYSTEM_OVERVIEW.md:13`, `197`) but missing. `dev_play.ipynb` and `dev_nav.ipynb` are debugging notebooks, not training ones.

**Class lists (FACT, from the model pickles):**

URA, 44 classes:
- **Buttons:** `button_change`, `button_claw_action`, `button_green`, `button_skip`, `button_white`
- **Claw / events / fans:** `claw_plushie`, `event_card`, `event_chain`, `event_choice`, `event_inspiration`, `fans_pyramid`
- **Lobby:** `lobby_infirmary`, `lobby_pal`, `lobby_races`, `lobby_recreation`, `lobby_rest`, `lobby_rest_summer`, `lobby_skills`, `lobby_tazuna`, `lobby_training`
- **Races:** `race_after_next`, `race_badge`, `race_race_day`, `race_square`, `race_square_locked`, `race_star`
- **Recreation / skills:** `recreation_row`, `skills_buy`, `skills_square`
- **Support cards:** `support_bar`, `support_card`, `support_card_rainbow`, `support_director`, `support_etsuko`, `support_hint`, `support_tazuna`, `support_type`
- **Training / UI:** `training_button`, `ui_energy`, `ui_goal`, `ui_mood`, `ui_skills_pts`, `ui_stats`, `ui_turns`

Unity Cup, 50 classes. Changes from URA:
- Adds `button_golden`, `button_pink`, `support_kashimoto`, `ui_clock`, `ui_turns_unity`, `unity_flame`, `unity_opponent_banner`, `unity_spirit`.
- Drops `event_inspiration` (Unity Cup uses `button_golden` instead) and `support_director`.

Nav (Team Trials / Daily Races / shop), 28 classes:
- **Opponent / buttons:** `banner_opponent`, `button_advance`, `button_change`, `button_green`, `button_pink`, `button_skip`, `button_white`
- **Races:** `race_daily_races`, `race_daily_races_monies`, `race_daily_races_monies_row`, `race_daily_races_sp`, `race_events`, `race_room_match`, `race_team_trials`, `race_team_trials_go`
- **Roulette / shop:** `roulette_button`, `shop_clock`, `shop_exchange`, `shop_parfait`, `shop_row`, `shop_shoes`, `shop_sp`, `shop_star_piece`
- **UI:** `ui_enhance`, `ui_home`, `ui_race`, `ui_scout`, `ui_story`

The pattern (FACT): YOLO only **locates** things. State is read by small colour heuristics on the YOLO crop:
- energy fill (`analyzers/energy_bar.py`)
- friendship-bar colour/fill: bottom 18% of the card, column majority (`friendship_bar.py:1-40`)
- hint badge: pink HSV ≈ (339°, 71, 100) in the top-right 40% of the card (`hint.py:1-40`)
- mood: hue centres AWFUL 276°, BAD 198°, NORMAL 49°, GOOD 19°, GREAT 339° (`mood.py:1-30`)
- race grade: OCR first, hue fallback (`badge.py`)

### 2.2 Overfitting failure mode

**FACT:**
- About 300 images.
- Validation comes from the same capture sessions (random stratified split), so mAP50 ≈ 0.99 says nothing about new trainees or devices.
- Each model is fine-tuned from the last one.
- The README admits it fails on "a character very different from my training dataset" (`README.md:279`).
- Unity Cup golden/race-day buttons were not recognised on a Pixel 2 XL until those images were added (`docs/TODO.md:429`, issue #76).
- A new race UI made it confuse the camera button with the skip button (`TODO.md:40`).
- "Silent" errors: `support_bar` at 0.31 conf is filtered out before the low-confidence frame saver ever sees it (`TODO.md:170`).
- Their own research note says detections drifted to 0.55–0.75 on other devices. The "fix" was lowering gates to 0.35 (`docs/ai/features/button-golden-robust/RESEARCH.md:13-21`).

**OPINION:** the classic symptom of a small detector trained on one machine's captures. The thresholds get tuned down until false positives appear.

### 2.3 Button active/inactive classifier (FACT)

`core/perception/is_button_active.py`:
- **Model:** sklearn `LogisticRegression(C=2.0, solver="liblinear")` on a **25-dim hand-made colour feature**:
  - a 12-bin hue histogram of "coloured" pixels (S≥60, V≥70)
  - S/V mean and std
  - purple fraction (H 135–170)
  - high-S and high-V fractions
  - L/A/B mean and std, after trimming a 3% border
  (`is_button_active.py:24-98`)
- **Training:** a folder of `on/` and `off/` crops (or `_on`/`_off` filenames), 5-fold CV printed, saved with joblib (`162-199`). The training crops come from `crop_yolo_classes.py`, which cuts YOLO-labelled boxes into per-class folders. The model file is 1 KB.
- **Use:** reloaded from disk on every call site; for example, race "View Results" active if p ≥ 0.51 (`core/actions/race.py:745-750`).

OPINION: a good, cheap idea. At a fixed 1920×1080, a plain mean-saturation/brightness threshold on a fixed ROI would likely do the same job.

### 2.4 Other small models (FACT)

- **Unity spirit colour:** a TinyCNN, 64×64 RGB in, 5 conv layers, classes `spirit_blue` and `spirit_white`, with an ONNX copy (`unity_cup_spirit_classifier.py:17-40`, `models/unity_spirit_classes.json`). It is loaded via Torch and called from `core/utils/training_check_helpers.py:160`.
- **SVHN digit classifier for turns** (`core/perception/digits.py`): commented out, dead.

### 2.5 PaddleOCR usage and disambiguation (FACT)

- **Engine:** PaddleOCR 3.3, PP-OCRv5. Mobile det/rec by default (`USE_FAST_OCR=True`), server models as an option (`main.py:98-103`). Doc-orientation, unwarp and textline-orientation are off, rec batch is 16, CPU only (`ocr/ocr_local.py:40-89`). `digits()` strips everything except digits and returns -1 if empty (`195-204`).
- **Stats** (`extractors/state.py:268-374`):
  1. Fast path: keep low-confidence characters and take the digits; accept 90–1200.
  2. Salvage path: drop "/1200", take the token, then map confusable letters, for example O/D/Q→0, I/l/|/!→1, Z→2, S→5, E/G→6, B→8, g/q→9, A→4 (`310-329`). A trailing letter becomes 0.
  3. Values >1200 → -1 (the code's own TODO says "improve when val is higher than 2k", `362-364`).
- **Turns** (`state.py:100-172`): try raw first. If the value is outside 1–30 and the frame is under 900 px tall, upscale ×4, drop the top 12%, keep the largest component, and map I/l/| to 1. Their TODO still lists "11 vs 1 fails" (`TODO.md:380`).
- **Skills:** normalise the text, then apply **required/forbidden token rules** before the fuzzy score. The rules live in `datasets/in_game/skill_matching_overrides.json` (43 entries). For example:
  - Standard Distance needs "standard" and must not contain "non".
  - Taking vs Keeping the Lead, Huge vs Staggering Lead, and Plan X vs Countermeasure are kept apart the same way.
  - Style-specific corners and straightaways, and Frenzied/Subdued debuffs, are handled too.
  The OCR match threshold was raised from 0.75 to 0.85 (`core/actions/skills.py:96`, `TODO.md:435`).
- **Buttons:** `Waiter.click_when` resolves several boxes of the same class by OCR of positive `texts` and `forbid_texts`, for example "NEXT" but not "TRY AGAIN" (`waiter.py:38-50`, `363-430`).

### 2.6 Event ownership: portrait matcher (FACT)

- **Text score:** the event title is OCR'd from the blue banner right of the `event_card` portrait (`core/actions/events.py:127-195`). The retrieval score is `0.82*text_sim + 0.11*img_sim + hint_bonus`, where `text_sim = 0.5*token_set + 0.3*ratio + 0.2*partial` (RapidFuzz) and `img_sim = 0.9*cv + 0.1*pHash` (`core/utils/event_processor.py:1531-1592`).
- **Pre-filters:** type, name, rarity, attribute and chain step from the preset deck and trainee. Each filter is kept only if it does not empty the pool (`1595-1651`).
- **Image match** (`analyzers/matching/base.py`):
  - multi-scale masked `TM_CCORR_NORMED` on gray (0.7) plus Canny edges (0.3) (`330-367`)
  - pHash and a 32×32 H-S histogram (weights 0.7/0.2/0.1, `74-94`)
  - gray-world white balance (`101`)
  - a **hair-region HSV mask** (rows 5–60%) so seasonal alts separate (`112-130`)
- **Templates:** GameTora portraits under `web/public/events/...`.
- **Chain step:** counted from `event_chain` boxes that are blue (`events.py:71-108`).
- **Unmatched event:** clicks the top option (`events.py:627`).

### 2.7 Template matching elsewhere (FACT)

- **Race banners:** matched with the same fused matcher (`analyzers/matching/race_banner.py`), against templates from `assets/races/templates/index.json`.
- **Ambiguity groups:** look-alike banners are listed in `datasets/in_game/race_banner_ambiguity.json`, for example Asahi Hai FS vs Hanshin JF, Derby vs Oaks, the JBC trio, and the URA/Grand Masters finals.
- **Support cards:** `support_card_matcher.py` matches cards to deck templates only when custom hint priorities exist.

---

## 3. Items the master prompt lists to take

| Item | What Umaplay does (FACT) | Where |
|---|---|---|
| **Weak-turn threshold per scenario** | `WEAK_TURN_SV_BY_SCENARIO = {ura: 1.0, unity_cup: 1.75}`, overridable per preset (`weakTurnSv`, 0–10). When energy ≤70 and the best allowed SV is below the threshold: PAL recreation if PAL is available and it is not the final season; else at energy ≥60 Wit if Wit SV ≥0.5; else rest. If SV meets the threshold, train anyway. | `settings.py:194-203`; `core/actions/ura/training_policy.py:778-814`; unity `training_policy.py:943-960` |
| Race pre-check SV | `RACE_PRECHECK_SV {ura 2.5, unity 4.0}`. A planned race marked **tentative** is skipped if a training tile beats this. | `settings.py:198-201`; `core/actions/lobby.py:1005-1141`; `ura/lobby.py:142-220` |
| **PAL / recreation policy** | YOLO `lobby_pal` sets `pal_available`. On the recreation screen, each `recreation_row` is mapped to a PAL by its face class (`support_tazuna`/`support_kashimoto`/`support_director`), else by OCR fuzzy match ≥0.65 against "Riko Kashimoto", "Tazuna Hayakawa", "Aoi Kiryuin" plus deck PALs. Blue chain arrows are counted, then the event DB is asked whether the next step gives energy. The result is persisted in `PalMemoryManager`; `any_next_energy()` turns REST into RECREATION (low energy, weak turn, auto-rest), never in the final season. | `lobby.py:1180-1330`; `core/utils/pal_memory.py:9-27`, `167-178`; `core/actions/training_policy.py:86-95`; `ura/training_policy.py:647-651` |
| Junior minimal mood | Separate mood floor for Junior year so it does not over-recreate. | `training_policy.py:109-113` |
| **Unity Cup knobs** | `burst_allowed_stats` [SPD, STA, PWR, WIT] blocks blue bursts on other stats. Scores: rainbowCombo 0.5, whiteSpiritFill 0.4, whiteSpiritExploded 0.13, whiteComboBase 0.2, whiteComboPerFill 0.25, blueSpiritEach 0.5, blueComboPerExtraFill 0.25. Multipliers split Junior/Classic vs Senior. `burstDeadline` (preSeniorNovEarlyTurns 4, finalSeasonExplodeLastTurns 2) gives blue ×2 / ×3. `opponentSelection` picks the banner slot per Unity race (race1 2, race2–4 1, defaultUnknown 1). | `settings.py:112-139`; unity `training_policy.py:134-292`; `unity_cup/agent.py:524`; `web/src/models/config.schema.ts:34-52` |
| **Skill memory** | Per-run JSON (`prefs/runtime_skill_memory*.json`) with seen and bought counts per skill and grade (◎/○/×). It resets when the preset, scenario or date is incompatible, and at career end. A target with "◎" wants 2 buys, else 1; a skill is skipped when its grade count is met, which still allows ○→◎ upgrades. | `core/utils/skill_memory.py:16-240`; `core/actions/skills.py:115-127`, `335-341`, `472-517`; `core/agent_scenario.py:175-195` |
| **Down-ranking hints for learned skills** | Each deck card may list `skillsRequiredForPriority`. Once **all** of them are bought, that card's hint value drops to 0. `recheckAfterHint` reopens Skills after taking such a hint. | `ura/training_check.py:104-123`; `agent_scenario.py:288-426` |
| **Web UI presets** | General settings: mode, window title, fast mode, try-again, max failure, hotkey, external processor, auto-rest minimum, undertrain threshold, top-stats focus, skill-check interval and SP delta. Each preset holds priority stats, target stats, minimal mood, junior style, skills to buy, SP check, planned races plus tentative flags, race-if-no-good-value, prioritise hint, weakTurnSv, racePrecheckSv, juniorMinimalMood, goalRaceForceTurns, six deck slots with per-card hint priority, and event overrides with reward-priority order and energy-overflow avoidance. Presets are grouped, drag-ordered, per scenario, and saved to `prefs/config.json` through the API. | `web/src/models/config.schema.ts:116-281`; `SYSTEM_OVERVIEW.md:213-223` |
| **Data scraper** | Source: **GameTora**. Skills come from the XHR JSON (`/data/umamusume/skills.<hash>.json`) or the HTML page. Events are collected by **manually copying the outerHTML** of the training-event-helper DOM into `datasets/events_full_html.txt`, then parsing it. `build_catalog.py` merges everything into `event_catalog.json`; portraits are downloaded by hand. The ivanbarreto fork adds a Selenium scraper and an `update.py`. | `datasets/scrape_skills.py:1-30`; `README.dev.md`; `datasets/scrape_events.py:55` |

---

## 4. Known failure modes

| # | Failure | Status | Evidence |
|---|---|---|---|
| 1 | **Overfit detector** (new trainees, devices, UI changes) | FACT | See section 2.2: `README.md:279`, `TODO.md:40`, `429`, `RESEARCH.md:13-21` |
| 2 | **Slow-net race desync** | FACT | `README.md:280` ("the sleep counter will break all the syncronization"). The race flow uses fixed waits (`sleep(5)`, `sleep(4)`, `sleep(3–3.5)`) and fixed windows (12 s confirm loop, 12 s skip loop) instead of waiting for a known screen (`race.py:759-830`). |
| 3 | **Primary display only** | FACT | `README.md:80`. Root cause is `ImageGrab.grab` without `all_screens` (section 1.4). Users with ultrawide and virtual monitors hit display problems (`TODO.md:145-158`). |
| 4 | Real mouse is taken over; game must stay in front | FACT | pyautogui (section 1.4) |
| 5 | Unknown screens are clicked through rather than stopped on | FACT | `ura/agent.py:140-189` |
| 6 | **No carat guard** | FACT | No "carat"/"jewel" anywhere. `_handle_retry_transition` auto-confirms "USE", "USE ITEM", "YES" after TRY AGAIN (`race.py:209-216`); users report it uses a clock even when told to stop (`TODO.md:184`). |
| 7 | Confidence gates drift and get relaxed to 0.35 | FACT | `settings.py:149-156` |
| 8 | Skill memory lost on F2 stop | FACT | `TODO.md:211` |
| 9 | Stat OCR capped at 1200; turn OCR 11 vs 1 confusion | FACT | `state.py:362`, `TODO.md:380` |
| 10 | HDR changes colours | FACT | `TODO.md:164`; breaks the HSV heuristics |
| 11 | Event-energy-overflow rotation loops (Kashimoto) | FACT | `TODO.md:56`, `142` |
| 12 | Wrong race picked from the list (Derby vs Oaks) | FACT | `TODO.md:115`; `race_banner_ambiguity.json` |
| 13 | Style-skill mix-ups (late-surger straightaways on pace runs) | FACT | `TODO.md:121`; this led to the token rules |
| 14 | Infinite loops in Team Trials and shop with nothing to do | FACT | `TODO.md:293-297` |
| 15 | Overlay toast drawn at x=32, screen-centre could land on the captured game area | OPINION | Risk only: capture is a screen copy, `main.py:553-558` |
| 16 | The two Torch + Paddle stacks are a heavy, fragile install | FACT / OPINION | README troubleshooting reinstall loop, `README.md:128-137`. Not suited to a 16 GB iGPU laptop. |

---

## 5. What Umabot should take, avoid, and reuse as data

### 5.1 Ideas to take (OPINION)

1. **YOLO finds the box, a cheap classifier reads the state.** Keep this split even with templates: an anchor or ROI first, then a colour/LR classifier for active/inactive, bar colour, hint badge or mood. Cheap, explainable and testable on fixtures.
2. **Save low-confidence frames automatically, then curate the worst N% per folder.** This is an active-learning loop (`yolo_local.py:84-110`, `settings.py:171-172`, `collect_data_training.py`). It matches our "stop and save the frame" rule. We go further: we also stop.
3. **OCR field validators**: range gates, confusable-character maps, and a raw-then-preprocessed two-pass read. Add cross-checks (monotonic stats, turn = previous − 1) that Umaplay lacks.
4. **Required/forbidden token rules for skill names**, applied before the fuzzy score. Build ours from master.mdb skill names.
5. **Event retrieval = text first, portrait second, deck/trainee pre-filters.** The pre-filters (only if non-empty) narrow the pool. For Steam we also have the side-panel Log tab with full event text (CLAUDE.md), which should beat the portrait for ownership.
6. **Per-run memories** (skills bought by grade, PAL chain step plus whether the next step gives energy). Persist them in our run DB keyed by career ID so a stop or restart keeps them (fixes failure 8).
7. **Per-scenario knobs in config:** weak-turn SV, race pre-check SV, tentative races, junior mood floor, and the Unity Cup burst allowlist and deadlines, with defaults as a starting point.
8. **A grouped preset system**; port it to the pywebview app.
9. **Perception behind small interfaces** (`IDetector`, `OCRInterface`), so fixtures and replays can stand in for the live game.

### 5.2 Things to avoid (OPINION)

- **Screen ID from object counts plus "click anything green" for Unknown.** Use an explicit screen classifier with an Unknown class, and an action → expected-screen check. On Unknown: stop and save.
- **Fixed sleeps for synchronisation.** Wait for a known screen with a timeout instead (fixes the race desync).
- **`ImageGrab` + pyautogui.** For Steam use **Windows Graphics Capture** (per-window, works when covered and on any monitor) and, for input, `SendInput`. Make the DPI awareness per-monitor. `PostMessage` clicks that do not need focus are worth testing on this Unity game, but SendInput with a foreground check is the safe default. Write it down in an ADR.
- **Ultralytics/Torch at runtime.** Ultralytics is AGPL-3.0 (stated in the weight files themselves). Export to ONNX and run with ONNX Runtime + OpenVINO EP; drop Paddle in favour of an ONNX OCR (RapidOCR-style PP-OCR ONNX) or templates for digits.
- **Lowering confidence gates to make a stuck flow move.** Treat drift as a dataset or template bug.
- **Auto-confirming any "USE"/"YES" dialog.** Every confirm goes through the carat guard first.
- **A detector that has to learn the whole UI.** At a fixed 1920×1080 Steam layout most elements sit at fixed positions.

### 5.3 Perception approach for Umabot: YOLO vs templates (OPINION)

Umaplay needed YOLO because it supports Steam, scrcpy phones of any resolution, BlueStacks and LDPlayer. Umabot is Steam-only at one resolution, so:

| Layer | Recommendation |
|---|---|
| **Primary** | Fixed ROIs + template/anchor matching for screen identity and buttons. Colour features for states (the Umaplay heuristics are a good list). OCR on fixed ROIs. Deterministic, no training data, and it fits the "never guess" rule. |
| **Fallback** | A YOLO11n trained on our own captures, only for objects whose position or count varies and where templates prove weak: support-card stack on training tiles, hint badges, event-choice count. Use Umaplay's class taxonomy as the label set. |
| **Budget** | Umaplay ran yolo11s/m at 832 px, too heavy for Iris Xe CPU at our latency target. Use n-size, ≤640 px on the 960×1080 half, OpenVINO. Measure before committing. |

Hold the detector to the master prompt's ≥2,000 frames, many trainees, and a held-out set from **different sessions** — Umaplay's random split hid its overfit.

### 5.4 Reusable as data (not code)

Nothing here is licensed, so we **retype** the facts below into our own files. Better still, we regenerate them from master.mdb, which is the ground truth for Global and which we already read.

| Data | Use for Umabot |
|---|---|
| **Class taxonomy**: 44 URA + 8 Unity Cup + 28 nav names (section 2.1) | Starting label set for fixtures and any detector. Names are generic UI terms. |
| Screen list from `classify_screen_*` (Lobby, LobbySummer, Training, Event, EventStale, Inspiration, Raceday, UnityCupRaceday, KashimotoTeam, RaceLobby, FinalScreen, ClawMachine) | Seed for our screen-classifier classes; add the carat/TP/error/maintenance screens it lacks |
| Mood hue centres (AWFUL 276°, BAD 198°, NORMAL 49°, GOOD 19°, GREAT 339°); hint pink ≈ 339°/71/100 | Starting values; re-measure on our captures |
| Look-alike race-banner groups (8 groups) | Test cases for our race picker |
| Skill disambiguation pairs (43 rules: standard/non-standard, taking/keeping lead, huge/staggering lead, Plan X/Countermeasure, style-specific corners/straights, debuffs) | Test cases for our skill-name matcher |
| PAL names (Riko Kashimoto, Tazuna Hayakawa, Aoi Kiryuin); condition names in `status.json` | Cross-check with master.mdb |
| Default knob values (sections 3 and 1) | Initial config values, to be tuned with autoresearch at milestone 3+ |
| `events.json`, `skills.json`, `races.json` (GameTora-scraped) | **Do not reuse.** Use master.mdb; GameTora only to fill gaps, with a cached scraper |

---

## 6. ivanbarreto__Umaplay differences (FACT)

Same code base; latest commit `4adb0f7`, 2026-01-27. The model files are identical (no diff). Differences:
- `core/utils/style_schedule.py` plus `StyleScheduleEditor.tsx`: change running style at set dates (`docs/ai/features/dynamic-running-style/SPEC.md`).
- `scripts/update_game_data.py` and `update.py`: Selenium/BeautifulSoup GameTora scraper with image downloads, plus a unified update command.
- More support-card portrait images.
- A `CLAUDE.md`.
- Small edits in the agents, settings, event processor and web event setup.

Idea worth noting: **a per-date running-style schedule**. Umaplay itself has only a junior style (`TODO.md:221`, `248-252`).
