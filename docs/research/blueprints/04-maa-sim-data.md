# 04 · MaaFramework, race simulators, game data

Date: 2026-11-12. Feeds three ADRs from `docs/MASTER_PROMPT.md` §4, §9, §11 and §15: the navigation layer, how we use the race simulator, and where game data comes from. The owner's overrides at the top of the master prompt apply: Steam Global PC only (1920×1080 borderless), never spend carats, the pywebview desktop app is the UI.

Method: everything under `C:\Users\edede\uma_ref` was read with Read/Grep/cat only. Nothing there was run, imported or installed. Public web pages were fetched without any personal data: PyPI `MaaFw`, GitHub MaaDebugger and MAA-Pretty-Derby, GameTora `robots.txt`, privacy policy and data manifest. The owner's Global `master.mdb` was copied to the session scratchpad and opened read-only (`?mode=ro`) to check table names and row counts.

Every claim is labelled **FACT** (what the code, docs or data show, with a citation) or **OPINION** (my assessment). Paths are relative to `uma_ref` unless stated. MF = `A\MaaXYZ__MaaFramework` (shallow clone, commit `00e5cd7`, 2026-11-11). KT = `D\kachi-dev__uma-tools`. AT = `D\alpha123__uma-tools`. ST = `D\alpha123__uma-skill-tools`.

Related surveys, cross-referenced rather than repeated: `docs/research/logic-survey/05-simulators.md` (career simulators: UmaAi, umasim, the old UmaBot sim) and `logic-survey/02-events-races-skills.md` (event, race and skill datasets in the bots).

---

## 1. MaaFramework

### 1.1 The pipeline model

**FACT.** A task is JSON: named nodes, each with `recognition`, `action` and `next` (MF `docs/en_us/3.1-PipelineProtocol.md:5-20`). Execution (`:24-48`):
- Start at an entry node (`tasker.post_task`).
- Take a screenshot and try each node in the current `next` list in order. The first hit wins and the rest are skipped.
- Run the winner's action, then move to its `next` list.
- If nothing in `next` hits before `timeout`, or the action fails, go to `on_error`.
- The task ends when `next` is empty, an error is not caught, or `StopTask` runs.

Node lifecycle: `pre_wait_freezes → pre_delay → action → (repeat) → post_wait_freezes → post_delay → screenshot → recognise next` (`:52-73`).

| Field | Meaning (FACT, 3.1-PipelineProtocol.md) |
|---|---|
| `recognition` | one of DirectHit, TemplateMatch, FeatureMatch, ColorMatch, OCR, NeuralNetworkClassify, NeuralNetworkDetect, And, Or, Custom (`:190-193`) |
| `action` | DoNothing, Click, LongPress, Swipe, MultiSwipe, Scroll, ClickKey, InputText, StartApp/StopApp, StopTask, Command, Shell, Screencap, Custom (`:195-198`) |
| `next` | ordered candidate list; the first recognised node runs (`:200-203`) |
| `timeout` | how long to keep retrying the `next` list, default 20 s, −1 = forever (`:217-221`) |
| `on_error` | taken on a `next` timeout or an action failure (`:223-226`) |
| `interrupt`, `is_sub` | **deprecated in v5.1**, replaced by the `[JumpBack]` node attribute (`:205-211`). A `[JumpBack]` node in `next` handles a popup, then returns to the parent and re-scans its `next` list (`:1466-1510`). This is MAA's global-interrupt mechanism. |
| others | `rate_limit` (min ms per scan round, default 1000, `:213-215`), `pre/post_delay` (default 200 ms, `:252-258`), `*_wait_freezes` (wait for a still screen, `:260-281`), `max_hit`, `anchor`, `inverse`, `enabled`, `focus` (callbacks), `attach` (free-form data) |

**FACT.** Templates must be cut from lossless frames scaled to 720p (`:486-488`, `1.1-QuickStarted.md:168`). By default the controller rescales every frame. `MaaCtrlOption_ScreenshotTargetShortSide/LongSide/UseRawSize` change that (MF `include/MaaFramework/MaaDef.h:225-236`).

### 1.2 Recognition primitives

| Primitive | FACT | Notes |
|---|---|---|
| TemplateMatch | OpenCV `matchTemplate`, default `TM_CCOEFF_NORMED`, threshold 0.7, optional green mask (`3.1:474-519`) | the same thing as our `umabot/vision/templates.py` |
| FeatureMatch | SIFT by default; KAZE/AKAZE/BRISK/ORB available; templates ≥ 64×64 (`:521-571`) | |
| ColorMatch | in-range mask in RGB/HSV/GRAY, pixel count, optional connected component (`:573-611`) | |
| OCR | PaddleOCR det+rec converted to ONNX: `det.onnx`, `rec.onnx`, `keys.txt` (`:646-648`, `1.1-QuickStarted.md:178-182`). Built on `fastdeploy_ppocr` + ONNX Runtime (MF `source/MaaFramework/CMakeLists.txt:14-15`). Has `expected` regex, `replace` and `only_rec` | the same model family as our `rapidocr` (PP-OCR ONNX) |
| NN classify | any ONNX classifier at a fixed ROI (`:655-673`) | |
| NN detect | ONNX YOLOv8/YOLOv11 exports (`:710-731`) | |
| And / Or / Custom | composites (`:772-901`). Custom calls a registered callback, which can be Python (`:903-927`) | |

**FACT, inference backends** (MF `MaaDef.h:145-189`): CPU, DirectML (adapter id from `EnumAdapters1`), CUDA, WebGPU (Dawn), NCNN (Android only). `Auto` tries "CUDA, then DirectML, then WebGPU, then CoreML, and falls back to CPU" (`:149`). The Windows package includes Microsoft's `DirectML.dll` (MF `README_en.md:273`). There is **no OpenVINO** provider (grep of `include/` and `docs/en_us`). **OPINION:** on Iris Xe, DirectML is the only GPU route. The master prompt's OpenVINO plan (§2) would need our own onnxruntime anyway.

### 1.3 Win32 controller

**FACT, input methods** (MF `docs/en_us/2.4-ControlMethods.md:191-203`):

| Method | Takes the cursor | Background |
|---|---|---|
| Seize (SendInput-style real cursor) | yes | no |
| SendMessage / PostMessage | no | yes ("Medium" compatibility, admin "Maybe") |
| …WithCursorPos | briefly | yes. "for apps that check real cursor position" |
| …WithWindowPos | no (window moves briefly) | yes |
| Interception (kernel driver) | no | no; needs a driver install |
| AnchoredTouch (`InjectSyntheticPointerInput`, WM_POINTER) | no | yes. Briefly raises the window if it is covered, ~70 ms flicker (`:212-216`) |

- **FACT.** The docs name Unity once: "Unity windows carry `CS_OWNDC` and work" with AnchoredTouch (`:215`). AnchoredTouch cannot scroll (`:213`).
- **FACT.** Screencap methods: GDI, FramePool (Windows Graphics Capture, background, Win10 1903+), DXGI desktop duplication (full screen, or cropped to the window), PrintWindow (background), ScreenDC (`:233-251`). FramePool and PrintWindow keep capturing even when the window is minimised (`:250`).
- **FACT.** The Python `Win32Controller` defaults to `screencap=Background` and `mouse=Seize` (MF `source/binding/Python/maa/controller.py:938-944`).
- **OPINION.** Whether Umamusume's Unity build accepts `PostMessage` clicks without focus is **unverified**. Many Unity titles read input through the Input System or raw input and ignore synthetic `WM_LBUTTON*`, so this has to be tested in-game. SendInput (our current `umabot/platform/input.py:41-62`) is the known-working path but needs the foreground and moves the cursor. AnchoredTouch is the most promising background option and can be tried without adopting MaaFramework: it is one Win32 API we could call through ctypes. Steam Global plus our carat guard does not need background play. It is a convenience.

### 1.4 Python binding, tools, licence

- **FACT.** PyPI `MaaFw` 5.16.0, released 2026-11-10. Requires Python ≥ 3.9. One Windows wheel, `maafw-5.16.0-py3-none-win_amd64.whl`, **36.7 MB** (PyPI page, fetched 2026-11-12). Binding dependencies: `numpy`, `strenum`, `MaaAgentBinary` (MF `source/binding/Python/pyproject.toml:1-9`).
- **FACT.** The binding is ctypes over `MaaFramework.dll` / `MaaToolkit.dll` (`maa/library.py:65-90`). Python can register `CustomRecognition` (`maa/custom_recognition.py:14-92`) and `CustomAction`. It can run one recognition directly on a numpy image with no pipeline (`Context.run_recognition_direct`, `maa/context.py:153-190`), override nodes and `next` lists at runtime (`:234-268`), and supply its own controller (`CustomController`, `maa/controller.py:1437`).
- **FACT.** MaaDebugger: MIT, Python (NiceGUI), installed with `uv tool install MaaDebugger` or from PyPI, serves on port 8011 (GitHub page). A Node rewrite is in preview (MF `README_en.md:85-86`). There is also a VS Code extension for pipeline editing and flow views (`:88-89`).
- **FACT.** MaaFramework is LGPL-3.0 (MF `README_en.md:269`, `LICENSE.md`).
- **OPINION, licence.** LGPL obligations apply only when you *convey* the library. For a private bot that is never distributed there are none. Even if it were shared, loading the unmodified DLL through ctypes is the "use the library" case LGPL allows, as long as the LGPL notice and library source/relinkability go along with it. No problem either way.

### 1.5 MAA-Pretty-Derby: how was it built?

**FACT.** It wasn't: the local clone is the unmodified MaaPracticeBoilerplate template. One commit (`6c06cc1`, 2025-03-21, "Initial commit"). The README title is "MaaPracticeBoilerplate" (`README.md:9`). LICENSE reads "Copyright (c) 2024 MaaXYZ". The only image is `assets/resource/image/empty.png`. `assets/interface.json` still targets `"window_regex": "Visual Studio"`. `agent/my_reco.py` is the template's sample `my_reco_222`. GitHub agrees (1 commit). Only its About text calls it a Taiwan-server Umamusume script, and INDEX.json:300-305 records "Android … ADB (TW server)". **There is no Umamusume MaaFramework project to learn from.** What it does show is the intended structure: JSON pipelines for navigation plus a Python "agent" process (`interface.json` `"agent": {"child_exec": "python"}`) for custom logic.

### 1.6 Adopt vs replicate (for ADR-1)

| | Adopt MaaFramework | Replicate its model in our Python |
|---|---|---|
| Already have | Nothing extra: capture, template, OCR (PP-OCR ONNX), clicks all exist in `umabot/` (`platform/capture.py`, `vision/templates.py`, `vision/ocr.py` uses `rapidocr`, `platform/input.py`) | ✓ |
| Navigation | Mature next/on_error/JumpBack/wait-freezes, battle-tested on many games (FACT: ~40 community projects, MF `README_en.md:66-254`) | We write a small screen-graph runner (~300-500 lines, OPINION) |
| Per-turn decisions | Must live in Python CustomRecognition/CustomAction callbacks, or `override_next` at runtime. The scorer, event resolver and carat guard sit behind a C ABI boundary | Plain Python. The decision engine sees typed `GameState` directly |
| Carat guard (hard rule) | Must be a Custom node or a JumpBack interrupt in *every* flow. A pipeline author can bypass it by adding a Click node | One choke point in our actor, already built (`umabot/safety/carat_guard.py`), and every click goes through it |
| "Unsure → stop and save frame" | Needs custom on_error handlers. The default behaviour is retry until timeout | Native to our design |
| Testing | Pipelines testable via `DbgController`/`ReplayController` (`controller.py:1265-1336`) | Our pytest fixtures in `tests/fixtures/` |
| Debugging | MaaDebugger, VS Code extension (big plus) | We add frame/overlay logging to the desktop app |
| Footprint | +36.7 MB wheel, own ONNX Runtime and OpenCV DLLs beside ours | none |
| Resolution | Works at 720p scale by default; our fixtures are 1920×1080 | unchanged |
| Background input | SendMessage/PostMessage/AnchoredTouch built in | callable via ctypes if wanted |
| Lock-in | Pipeline JSON is MAA-specific; version churn (v5.0→v5.11 changed fields, `3.1:173-186`) | none |

---

## 2. Umalator / uma-tools race simulator

### 2.1 Structure

- **FACT.** The engine is `uma-skill-tools` (TypeScript, GPL-3.0-or-later, ST `package.json`).
- **FACT.** `RaceSolver.ts` integrates position and velocity over time. Skills are effects with trigger regions plus dynamic conditions (ST `README.md:24`). The condition parser turns skill conditions into course regions, and sample policies pick activation points (`README.md:26-30`).
- **FACT.** It "does not fully simulate a race, only simulates one uma" (`README.md:37`). Position keep is mostly not modelled (`:43`). Order conditions are assumed true (`:49`). There are no lanes (`:53`), no scaling effects (`:75`), no cooldowns (`:79`).
- **FACT, API.** `RaceSolverBuilder(nsamples)` with fluent setters `.seed .course .mood .ground .weather .season .time .grade .popularity .order .numUmas .horse .pacer .addSkill .posKeepMode .mode .skillWisdomCheck .rushedKakari .competeFight .leadCompetition .laneMovement .fork` (KT `uma-skill-tools/RaceSolverBuilder.ts:391-797`). `build()` yields one `RaceSolver` per sample (`:822-887`). The caller then calls `solver.step(1/15)` until the finish (KT `umalator/compare.ts:280-311`).
- **FACT, inputs.** `HorseDesc` = speed, stamina, power, guts, wisdom, strategy, distance/surface/strategy aptitude, mood (`RaceSolverBuilder.ts:17-28`). The course is an id into `course_data.json`. Race params are ground, weather, season, time, grade (`:423-433`). Skills are master.mdb skill ids.
- **FACT, outputs.** `runComparison(nsamples, course, racedef, uma1, uma2, pacer, options)` (KT `compare.ts:15`) returns the sorted per-sample difference in **bashin** (`posDifference / 2.5`, `:472`), min/max/mean/median runs, stamina stats (HP-out position, full-spurt rate), and rushed / lead-competition / compete-fight stats (`:609-620`).
- **FACT, skill chart.** For each candidate skill, the worker runs uma vs uma+skill and records min/max/mean/median bashin (KT `umalator/simulator.worker.ts:80-108`). **This is the skill-valuation primitive §8.6 needs.** It does not output finish-time distributions directly. The solver state gives time and position, so we could add that.

### 2.2 Headless use

- **FACT.** ST ships command-line tools run with `ts-node`. `gain.ts` simulates a uma definition JSON with and without the given skills and prints min/max/median/mean bashin. It also has `--csv` and `--dump` (ST `tools/README.md:9-25`, `tools/gain.ts:14-36`). Defaults are 500 samples (`tools/README.md:19`) and a timestep set by `--timestep` (`ToolCLI.ts:203`). `compare.ts` compares two uma definitions (`tools/README.md:41-43`). The uma format is `tools/nige.json:1-12`. The engine files import only JSON data and each other, with no DOM (grep of `window.|document.` in `uma-skill-tools/*.ts` finds nothing).
- **FACT.** The kachi-dev improvements (wit variance, extended position keep, desynced RNG, lane movement, several bug fixes; KT `README.md:8-20`) live in KT's vendored `uma-skill-tools` plus `umalator/compare.ts`, which uses the UI's Immutable.js `HorseState` (`compare.ts:9`). **The local clone does not build:** `compare.ts:5` and `RaceSolverBuilder.ts:11` import `EnhancedHpPolicy`, and that file is absent. Its web build also embeds PostHog telemetry (`umalator/telemetry.ts:5`) and a Gemini OCR call (`umalator/GeminiOCR.ts:5`). Neither belongs in a headless wrapper.
- **OPINION.** Yes, it can run headless as a Node subprocess: a ~100-line TS script on top of `RaceSolverBuilder` (the same logic as `gain.ts`) reading JSON on stdin and writing results on stdout. Take the engine from a fresh upstream checkout (alpha123/uma-skill-tools, or kachi-dev with the missing file), never from `uma_ref`, and bundle it with esbuild to one `.js` so there are no runtime npm dependencies.
- **Speed. FACT:** there are no recorded numbers. ST has a benchmark harness (`test/bench/bench.ts`) but no results, and `tools/README.md:19` only says "relatively fast". **OPINION (estimate, to measure in a spike):** a 2,400 m race is ~150 s of race time, so ~2,250 steps at 1/15 s. In V8 that should be about 1-5 ms per sample. 500 samples × 2 runs is then ~1-5 s per skill, and a 20-skill shop is roughly 20-100 s. That is too slow inside a 1.5 s turn budget (§1) but fine for the end-of-career buy, or with results cached per (course, style, stat band, skill).

### 2.3 Global data coverage

| Copy | Last commit | Skills / courses in `skill_data.json` / `course_data.json` (FACT, counted) |
|---|---|---|
| AT `umalator-global/` | 2026-11-08 "update game data (global)" | 731 / 119 |
| KT `umalator-global/` | 2026-07-07 "new umas" | 652 / 107 |
| ST `data/` (JP) | 2026-03-17 | 1,963 / 138 |
| owner's Global master.mdb | today | `skill_data` 752 rows, `race_course_set` 121 rows |

- **FACT.** The data is generated straight from master.mdb. `make_skill_data.pl master.mdb` (ST `tools/make_skill_data.pl:10,39-52`). `make_course_data.pl master.mdb courseeventparam` (`tools/make_course_data.pl:10,53-71`), which also needs `CourseParamTable.json` from the asset bundles. Global names and costs come from `text_data` category 47 and `single_mode_skill_need_point` (AT `umalator-global/make_global_skillnames.pl:22`, `make_global_skill_meta.pl:21`). AT's `update.bat:4,9` regenerates everything from a local master.mdb.
- **OPINION.** For freshness, prefer alpha123 (Nov 2026) over kachi-dev (Jul 2026), and port kachi-dev's mechanics fixes only where they matter. Skill data can be regenerated from our own master.mdb with a Python port of the Perl SQL (facts, not GPL expression). Course geometry is the one input that needs asset extraction, so ship AT's `course_data.json` and refresh it when new tracks appear.

### 2.4 Licence of calling GPL as a separate process

**OPINION, not legal advice.** GPL-3.0 obligations start when you *convey* the program. A private bot that is never distributed has none, so we may even modify the sim. If the bot is ever shared, the FSF's view is that separate programs talking through pipes or command-line arguments are normally separate works ("aggregate"). Keep that boundary clean: a plain JSON request/response over stdin/stdout, the GPL bundle shipped as its own file with its licence and source link, and no GPL code copied into our Python. This matches CLAUDE.md ("No code from GPL projects (uma-tools/Umalator); ideas only"). **That rule forbids copying code into our tree, not running a GPL tool beside it. The owner should confirm this reading in the ADR.**

---

## 3. Game data: GameTora, master.mdb, bundled sets

### 3.1 What GameTora has

- **FACT, from the public manifest** `gametora.com/data/manifests/umamusume.json` (fetched 2026-11-12). It lists datasets including `support-cards`, `support_effects`, `character-cards`, `skills`, `training_events/{char,char_card,friend,group,scenario,shared,sr,ssr,race_hints}`, `dict/evrew` (event rewards), `dict/te_names_*`, `races`, `race_instances`, `racetracks`, `scenarios`, `factors`, `en/events/champions-meeting`, `en/events/legend-race`, `career-calendar`, `ura-objectives` and `en/foresight/timeline` (predicted Global releases).
- **FACT.** Each dataset is a static JSON file, `/data/umamusume/<key>.<hash>.json` (UmaTools `scripts/data/gametora.js:280-288`). Event names and rewards are XOR-obfuscated, "reverse-engineered from frontend JS" (`gametora.js:48-50`).
- **FACT, robots.txt** (fetched 2026-11-12). `User-agent: *` disallows only `/404`, `/500`, `/patron-zone`, `/cdn-cgi/`, `/loc/` and two event paths. `/data/` is not disallowed. There is no crawl-delay.
- **FACT.** No terms-of-use page was found: `/terms-of-use` and `/about` return 404, and the privacy policy links none.
- **OPINION.** Scraping is not forbidden by robots.txt, but the obfuscation is a clear signal that GameTora does not want bulk reuse. A respectful approach is: fetch a handful of datasets at most once per game patch, cache them, use a generic UA, never re-host, credit GameTora. Better still, don't depend on it.

### 3.2 What master.mdb gives (owner's Global copy, read-only)

**FACT, row counts:**
- Skills and stats: `skill_data` 752, `single_mode_skill_need_point` 597, `single_mode_training_effect` 224, `succession_factor` 1,215, `text_data` 54,253.
- Cards and trainees: `support_card_data` 271, `support_card_effect_table` 2,278, `support_card_unique_effect` 185, `card_data` 117.
- Races: `race` 1,557, `race_instance` 1,852, `race_course_set` 121, `single_mode_route_race` 922 (goal races).
- Champions Meeting: `champions_schedule` 22, `champions_race_condition` 154, `champions_round_schedule` 132, `race_condition` 32. `race_condition` holds season/weather/ground with `rate` weights, so CM ground and weather are drawn from weighted rows.
- Events: `single_mode_story_data` 8,900 (who owns each event). The newest CM (id 22) starts 2026-11-17 22:00 UTC on race instance 600026.

**FACT.** The only event-reward tables are `single_mode_event_choice_reward` (36 rows: `disp_type` plus three `effect_value_type`s) and `single_mode_event_cr_priority` (59). Both are display metadata, not per-option effects. So option effects are **not** in master.mdb, which agrees with `02-events-races-skills.md:56,116`. On Steam Global the side panel shows each option's exact effects (CLAUDE.md "Game facts"), so the bot can read them from the screen.

### 3.3 Offline datasets already in uma_ref

| Dataset | Content | Fresh | Licence (INDEX.json) | Use |
|---|---|---|---|---|
| `A\AkiraVD__uma-autoplay\data\events\*.json` | EN events, GameTora shape (uma, support, Trackblazer, GC, URA) | 2026-10-19 | MIT repo; data scraped from GameTora | **fallback event table** (already recommended in `02-…md:104,125`) |
| `A\ivanbarreto__Umaplay\datasets\in_game\events.json` | EN structured option effects, `gametora_id`, built by `datasets/scrape_events.py` | 2026-01-27 | none | ideas only; older |
| `D\daftuyda__UmaTools\public\assets\` | `skills_all.json` 4.1 MB, `support_card.json`, `support_hints.json`, `races.json` (GameTora + GameWith + master) | 2026-11-10 | none | cross-check only |
| AT `umalator-global\*.json` | sim skill/course data from Global master.mdb | 2026-11-08 | GPL-3.0 | sim input (as data shipped with the sim bundle) |
| `C\TheCing__Trackside\data\` | `event_titles.json` (story id → EN title), `course_specs.json`, `cm_presets.json`, skill data | 2026-10-12 | MIT | event-title cross-check |
| `D\mikumifa__uma-tools\scripts\champions_schedule.py` | CM schedule query (`champions_schedule ⋈ champions_race_condition ⋈ race_instance`, `:21-39`); CSV is CN | 2026-09-17 | none | query idea (we rewrite it) |
| `C\Cilda__UmaUmaChecker\…\Events.json`, `C\kakuun333__UmaAssistant` | JP / TW events | 2026-11 / 2025-01 | MIT / ? | no (not EN) |

### 3.4 Source per catalog (recommendation)

| Catalog | Primary | Secondary | Why (OPINION) |
|---|---|---|---|
| Trainees, aptitudes, growth % | master.mdb | — | already exported by `tools/export_roster.py` |
| Support cards + effects + uniques | master.mdb | GameTora `support_effects` for cross-check | exact Global values |
| Skills (cost, conditions, effects, names) | master.mdb | — | also the sim's input |
| Races, calendar, fans, goal races | master.mdb (`race*`, `single_mode_route_race`) | — | `02-…md:200-208` |
| Event titles + owner | master.mdb (`text_data` 181, `single_mode_story_data`) | Trackside titles | |
| Event option effects | **screen** (side panel) | AkiraVD GameTora JSON (bundled, MIT) for chain-event overrides and unreadable panels | not in master.mdb |
| CM spec (track, ground/weather weights, dates) | master.mdb `champions_*` + `race_condition` | GameTora `en/events/champions-meeting` page for a human check | live and exact |
| Course geometry (sim) | AT `course_data.json` | refresh from asset bundles if a new track appears | needs asset extraction |
| Upcoming Global releases | GameTora `foresight` (manual look) | — | planning only, not runtime |

---

## 4. Recommendations

### ADR-1 Navigation layer: **replicate the pipeline model in Python; don't adopt MaaFramework**

- *Decisive facts:* MaaFramework's primitives duplicate what `umabot/` already has, including the same PP-OCR ONNX family (§1.2). It has no OpenVINO EP (§1.2). Per-turn decisions would have to run as callbacks behind a C ABI (§1.4). The only Umamusume MAA project is an empty template (§1.5). The carat guard and "unsure → stop" rules are easiest to enforce at one Python choke point (§1.6).
- *Take from MAA (ideas):*
  - nodes = (recognise, act, `next`, `timeout`, `on_error`)
  - `[JumpBack]` interrupt handlers for popups
  - `wait_freezes` (act only on a still screen)
  - `rate_limit`, `max_hit`
  - a declarative screen table in YAML/JSON
  - a MaaDebugger-style "why did this node hit" overlay in our desktop app
- *Trade-off:* we lose MAA's polished debugger and its background input methods. We have to write and test the runner ourselves (OPINION: a few hundred lines). If SendInput's foreground need becomes a problem, try AnchoredTouch or PostMessage on the game through ctypes before considering MAA.

### ADR-2 Race simulator: **wrap uma-skill-tools as a Node subprocess, offline and cached; don't port**

- *Decisive facts:* the engine is headless, has a builder API and CLI tools (§2.2). It outputs per-sample bashin distributions that are exactly the skill value (§2.1). Its data is regenerated from master.mdb (§2.3). GPL is respected by keeping it a separate program with a JSON boundary and no copied code (§2.4).
- *Plan:*
  1. Spike: fetch alpha123/uma-skill-tools upstream (not uma_ref) into `vendor/sim/` with its licence.
  2. Esbuild one `sim.js`.
  3. Write a stdin/stdout JSON protocol: course id, ground, weather, season, stats, style, aptitudes, mood, base skills, candidate skills, nsamples, seed.
  4. Measure ms per sample.
  5. Cache values by (course, style, stat bucket, skill).
  6. Use them at the final skill buy and in CM build planning. Use a lookup or heuristic inside turn decisions, not live sims.
- Port kachi-dev's wit-variance and spurt fixes later, after the bundle works.
- *Trade-off:* it needs Node.js (~30 MB) on the laptop. It is one-uma only: position keep, debuffs and order conditions are approximate (§2.1). That is fine for ranking skills, weak for CM team win rates. §9.4's "simulated win rate against a field" is not available from this engine.

### ADR-3 Game data: **master.mdb first, the screen for event effects, a bundled GameTora-derived event file as fallback, no scheduled GameTora scraper**

- *Decisive facts:* master.mdb already holds supports, skills, races, goal races, trainees and full CM schedules and conditions (§3.2). The only gap is event option effects, which the Steam side panel shows on screen (§3.2), plus chain-event outcomes, which AkiraVD's MIT-repo GameTora JSON covers (§3.3). GameTora has no terms page and allows `/data/` in robots.txt, but obfuscates its event data (§3.1).
- *Plan:*
  - Versioned catalogs in `data/catalog/<master.mdb sha>/` built by our own exporter.
  - Diff them on every game patch to report new cards, skills and events (§11).
  - An optional, manual, rate-limited `tools/fetch_gametora.py` that pulls 2-3 datasets once per patch for cross-checks, cached locally and never re-hosted.
- *Trade-off:* text that lives only in asset bundles (option labels, chain logic) and future-release info need the screen or GameTora. The bot can't know an event's options before it appears, so lookahead on events is limited to the fallback table.
