# Blueprint analysis (M0)

Date: 2026-11-12. Master prompt §4 asks for a comparison of the blueprint projects before core code. Four read-only
studies did the reading; this page compares them and says what Umabot takes. Full reports, with file:line citations and
FACT/OPINION labels:

- [01 Umaplay](research/blueprints/01-umaplay.md) (Magody, no licence)
- [02 UAT chain + samsulpanjul](research/blueprints/02-uat-samsulpanjul.md) (TomerGamerTV / shiokaze / BrayAlter / frnzwill21: no or custom licence)
- [03 steve1316 + auto-derby](research/blueprints/03-steve1316-autoderby.md) (GPL-3.0 / MIT)
- [04 MaaFramework, Umalator, GameTora](research/blueprints/04-maa-sim-data.md) (LGPL-3.0 / GPL-3.0 / website)

Decision logic (training, events, races, skills, Grand Concert, Unity Cup, Trackblazer, simulators) was surveyed earlier
in [`research/logic-survey/`](research/logic-survey/) and is not repeated here.

The owner's overrides apply throughout: Steam PC only, never spend carats, the desktop app is the UI
([MASTER_PROMPT.md](MASTER_PROMPT.md), ADRs 0001–0004).

## 1. Side by side

| | Umaplay | UAT (TomerGamerTV) | samsulpanjul | steve1316 | auto-derby | MaaFramework |
|---|---|---|---|---|---|---|
| Platform | Steam + scrcpy/ADB | Emulator ADB 720×1280 | **Steam 1920×1080** + emulator | On-device Android | JP DMM PC + ADB | Any (Win32, ADB) |
| Screen identity | Rules over YOLO detections | All screens checked in parallel; first match wins | Templates | Templates + dialog-title OCR | Templates on a 540 px frame, masks | Ordered `next` list per node |
| Element finding | YOLO11 s/m at 832 px (44–50 classes) | Templates | Fixed regions | Templates, fixed scale list | Templates + brightness for greyed | Template, feature, colour, OCR, NN |
| OCR | PaddleOCR + digit fixes, range checks | PaddleOCR | EasyOCR/Tesseract | Tesseract + fuzzy ≥ 0.90 | JP OCR | PaddleOCR ONNX |
| Steam capture | `ImageGrab` of the screen (primary display, uncovered) | – | `mss` of the screen | – | `PrintWindow` (works covered) | GDI / **WGC** / DXGI / PrintWindow |
| Input | pyautogui real cursor | ADB | Real cursor, ±5 px | Accessibility taps | Topmost + real cursor, then restore | Seize, PostMessage, **AnchoredTouch** |
| Unknown screen | Clicks any green/white button | Blind clicks | Retry | Back out once, then stop | Waits forever | `on_error` node |
| Carat safety | None (auto-confirms "USE" after a lost race) | Option to refill with carats by fixed clicks | `--cm` mode spends 30 | Dialog table | "Using ticket" check before CM confirm | – |
| Meta loop | Partial | **Full**: TP, start, friend card, restarts, play windows | One career | Dailies | CM/team/legend/daily jobs | – |
| Champions Meeting | – | – | Spends carats | – | Taps known buttons; no team building | – |
| Tests | Few | None | None | Unit tests | Some | Framework tests |

## 2. What Umabot takes

| Idea | From | How it lands in Umabot |
|---|---|---|
| Declarative pipeline: node = recognition + action + `next` + timeout + `on_error`; popup nodes that handle and jump back; wait for a still frame | MaaFramework | Our own Python navigation layer (ADR 0008) |
| Dialog handling: spot any dialog by its title bar, read the title, look it up in a table; each dialog knows its own buttons | steve1316, UAT (48 titles) | Dialog registry; the carat guard lives in it and in the single click path |
| Fixed regions + templates for one resolution; brightness/colour checks for greyed buttons, bond colours, mood, energy | auto-derby, Umaplay heuristics, our first build | Perception v1 (ADR 0006) |
| OCR range checks, letter-to-digit fixes, required/forbidden words for look-alike names | Umaplay | Field validators |
| Event matching: title text first, then owner portrait, narrowed to the current deck and trainee | Umaplay, prompt §8.5 | Event resolver |
| Auto-saving low-confidence frames for labelling | Umaplay | Active-learning queue (prompt §6) |
| Frozen-screen restart (~90 s), repeated-click restart (11×), decision reset after 10 s unread | UAT | Recovery playbooks, with escalation that ends in pause + notify (never endless restarts) |
| Play windows with a daily random offset; close the game outside the window | UAT | Supervisor schedule, in minutes, with a daily runtime cap; finish the current turn first |
| Friend-card search by name + level, with refresh | UAT | Meta loop (prompt §10), with a refresh cap |
| Team-race opponent choice (bonus marker → most good predictions → weakest) | auto-derby, steve1316 | Dailies |
| JSON-lines log with debug images tied to log lines, size-capped | auto-derby, steve1316 | Telemetry (prompt §13) |
| Per-scenario hook table | steve1316 | `ScenarioPolicy` plugins |
| Per-race BAN/LESS/MORE/PICK tables | auto-derby | Preset data for the race scheduler |
| Weak-turn threshold per scenario (1.0 URA, 1.75 Unity Cup) | Umaplay | Value-model config |
| Stat soft/hard caps near target (−10 % … −30 %) | UAT | Stat utility curves |
| Skill-value-by-simulation (race with and without the skill) | uma-skill-tools | Separate Node process, offline, cached (ADR 0009) |

Code that may be adapted (MIT, with attribution): auto-derby's master.mdb race query and log/debug-image format;
AkiraVD's event-effects parser (logic survey 02). Everything else is ideas only (ADR 0004).

## 3. What Umabot avoids

- Clicking anything on an unknown screen (Umaplay, UAT). Unknown → save the frame, recovery playbook, then pause.
- Acting on whichever screen match finishes first (UAT). Screens are checked in a fixed priority order and must be
  unambiguous.
- Fixed sleeps around races (Umaplay's race desync). Every action waits for its expected next screen (prompt §5).
- Any carat path (UAT, Umaplay, samsulpanjul, frnzwill21's fixed-point TP refill). A limited-shop exchange is treated as
  a possible carat spend until proven otherwise.
- Restarting forever; `shutdown /s` after failed recoveries (frnzwill21); unbounded friend-card loops; spending an alarm
  clock on every lost race.
- Training on ~300 frames from the same sessions and validating on them (Umaplay's overfit). Any model we train uses a
  held-out set from different sessions and trainees.
- Opening master.mdb read-write (auto-derby) and log cleanup that deletes race records (auto-derby bug).
- Screen-copy capture that breaks when the game is covered or on a second monitor (Umaplay, samsulpanjul).

## 4. Gaps no blueprint fills

- **Champions Meeting** (prompt §9): no blueprint builds teams, picks leagues or tracks rounds. auto-derby only taps
  through. This is new work; the simulator (ADR 0009) covers one runner, so team win rates need our own model.
- **Background input on Steam**: every Steam bot moves the real cursor. MaaFramework's AnchoredTouch
  (`InjectSyntheticPointerInput`) may work on Unity windows without the foreground; unverified in this game (ADR 0005).
- **Resume mid-career after a crash** (prompt §7): UAT keeps no career state across restarts. Ours persists state every
  turn in the run DB.
- **Veteran management, parent scoring by sparks** (prompt §10): no blueprint does it well.

## 5. Recommendations carried into ADRs

| ADR | Decision |
|---|---|
| 0005 Capture and input | Windows Graphics Capture of the game window, PrintWindow fallback; SendInput with the game in front; try AnchoredTouch in a spike |
| 0006 Perception | Fixed regions + templates + colour + OCR first; a YOLO11n detector only for variable objects, gated by data and benchmarks |
| 0007 OCR and runtime | RapidOCR (PaddleOCR models in ONNX) on ONNX Runtime CPU; OpenVINO measured, not assumed |
| 0008 Navigation | Our own MaaFramework-style pipeline in Python; don't adopt MaaFramework |
| 0009 Race simulator | uma-skill-tools as a separate Node process, offline and cached |
| 0010 Game data | master.mdb first; the screen for event effects; a bundled MIT event file as fallback; no scheduled scraper |
| 0011 Tooling and config | uv, ruff, mypy --strict, pytest + hypothesis, pydantic v2, YAML config, structlog, SQLite run DB, typer |
| 0012 Repo and reuse | The prompt's layout on a `restart` branch; first-build parts move in only with their tests |
