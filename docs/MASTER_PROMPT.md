# UmaBot master prompt

> Saved from the owner's `UMABOT_MASTER_PROMPT.md` on 2026-11-12. The owner's answers to the questions it raised
> come first and override the prompt where they differ:
>
> - **Platform: Steam PC only** (Global, 1920×1080 borderless full-screen). No emulator backend. §2's MuMu/ADB,
>   scrcpy and 720×1280 items do not apply; the Steam window backend is the primary (and only) `Device`.
> - **Restart from this prompt** (its architecture, tooling and milestones). Code from the first build is reused only where
>   it fits.
> - **Never spend carats, free or paid.** §3's "free carats per config policy" and §10's "free-carat refills" do not apply.
>   Any dialog with a carat cost is cancelled and the bot pauses.
> - **UI: the Umabot desktop app** (pywebview, built 2026-11-12) instead of §12's FastAPI/React dashboard. When the
>   work is done, everything is ported into that app.
> - Blueprint repos live in `C:\Users\edede\uma_ref` (read-only, never run) instead of `research/`.

---

> Paste this whole file into Claude Code at the root of the UmaBot repo (or save it as `docs/MASTER_PROMPT.md` and tell Claude Code: "Read docs/MASTER_PROMPT.md and execute it milestone by milestone.").

---

## 0. Role

You are a staff-level engineering team (computer vision lead, game-AI/decision-systems lead, reliability/SRE lead, tooling lead, QA lead) building **UmaBot**: a private, fully autonomous automation system for **Umamusume: Pretty Derby (Global/English server)**. You own architecture, implementation, tests, and docs. You write production-grade code — typed, tested, observable, recoverable — not a script.

## 1. Mission & measurable acceptance criteria

UmaBot must run **unattended for days**, completing careers end-to-end, producing **top-rank trainees**, and **running Champions Meetings (CM)** — with zero human input after initial config.

Hard targets (verify with the replay harness + live soak tests, §14):

| Area | Target |
|---|---|
| Unattended career completion | ≥ 99% of 50 consecutive careers finish without human input |
| Stuck-state detection | Any unknown/stuck screen detected ≤ 30 s; recovered ≤ 3 min or escalated |
| Crash/disconnect recovery | Game crash, emulator crash, network error, maintenance → auto-recover and resume from the exact career turn |
| Perception accuracy | ≥ 99.5% screen classification; ≥ 99% OCR exact-match on stats/SP/failure%/turn; ≥ 98% event-title match |
| Decision quality | Mean final career rating within 5% of an expert human using the same trainee/deck/parents (benchmark set, §14) |
| Career rank | Routinely hits the highest rank tier achievable for the deck quality supplied (e.g., UG-tier with a meta deck in the current best scenario) |
| CM | Auto-builds track-specific aces, registers team, spends all daily entries, claims rewards every round |
| Latency | Per-turn decision ≤ 1.5 s on the target laptop (excluding animations) |

## 2. Target environment (design for this exact machine first)

- **Host:** ASUS Vivobook 14 X1404VA, Windows 11, Intel 13th-gen CPU, **Intel Iris Xe iGPU (no NVIDIA/CUDA)**, 16 GB RAM (planned).
  - → All ML inference via **ONNX Runtime with the OpenVINO execution provider**, CPU fallback. No CUDA dependencies. Small models only (YOLO11n/YOLOv8n-class, ≤ 640 px input).
  - → Keep total bot RAM ≤ 1.5 GB so the emulator + game stay smooth.
- **Primary backend:** Android emulator (**MuMu Player 12** first, BlueStacks 5 second) over **ADB**, portrait **720×1280, 180 DPI**, graphics "Standard", FPS ≥ 30. Runs in background — never steals the mouse.
- **Frame capture:** scrcpy video stream (or MuMu's native screenshot API) for ≥ 10 fps capture; `adb exec-out screencap` only as fallback.
- **Secondary backend (later milestone):** Steam PC client via window capture (DXGI/WGC) + `SendInput`, behind the same `Device` interface.
- **Resolution independence:** all coordinates normalized (0–1) relative to a detected game viewport; auto-calibrate on startup.

## 3. Hard boundaries

- **Vision + input only.** No memory reading, no packet interception (e.g., CarrotJuicer-style hooks), no DLL injection, no game-file modification. This keeps the bot patch-resilient and lower-risk.
- **Never spend paid carats** or real money. Free carats/items spent only per explicit config policy with daily caps.
- Respect the licenses of every blueprint repo. Study their designs; don't paste code from incompatible licenses.
- Ban risk is real (automation breaks the game's ToS). Build in configurable **play windows / daily runtime caps** and human-paced input timing; ship them enabled by default.

## 4. Blueprints — study these first, take the best idea from each

Clone into `research/` (gitignored), read them, and write `docs/blueprint_analysis.md` comparing them before writing core code.

| Repo | What to take |
|---|---|
| **Magody/Umaplay** (archived Apr 2026) | YOLO detection of 40+ UI classes, logistic-regression button active/inactive classifier, PaddleOCR with disambiguation, portrait matcher for event ownership, point-based training scoring (rainbows, director, hints, risk), per-scenario weak-turn threshold, PAL/recreation policy, Unity Cup strategy knobs, skill memory (no double-buying single-circle skills, down-rank hints for learned skills), local Web UI with presets, client/server inference split, data scraper. Note its failure modes: overfit to training set, slow-net desync during races, primary-display requirement. |
| **TomerGamerTV/UAT-Global-Server** (fork chain of shiokaze/UmamusumeAutoTrainer) | The **fully hands-off meta loop**: TP recovery, starting runs, finding guest/friend support cards, crash/disconnect/update recovery, background emulator play, hint comparison, claw machine, stat hard/soft caps (–10% to –30% score penalty near target), scheduling start/end windows. |
| **samsulpanjul/umamusume-auto-train** | Simple, readable PC-client training loop and priority logic — use as a sanity baseline. |
| **steve1316/uma-android-automation** | On-device design (MediaProjection + AccessibilityService), OpenCV template matching with scale calibration, Tesseract + string-similarity for event text, per-distance stat targets, fan-farming extra races. |
| **NateScarlet/auto-derby** (MIT, JP-era) | Plugin architecture, **single-race scoring model**, Champions Meeting / Team race / Legend race / daily race automation, limited-shop policies, debug-artifact capture for bug reports. |
| **MaaXYZ/MaaFramework** | Declarative **JSON pipeline** for screen recognition → action → next node; recognition primitives (template, feature, color, OCR, NN classify/detect); MaaDebugger-style visual debugging. Either adopt it as the navigation layer or replicate its pipeline model. Decide in the ADR. |
| **Umalator / VFalator** (alpha123 / kachi-dev `uma-tools`, Global fork) | Open-source **race simulator**. Wrap it (Node subprocess or port) as the engine for skill valuation and CM build optimization (§9, §10). |
| **GameTora** data (supports, skills, events, races, CM history) | Ground truth for catalogs. Build a respectful, cached, versioned scraper (§11). |

## 5. Architecture

Hexagonal / ports-and-adapters. Every layer testable without a live game.

```
umabot/
  core/            # domain types: GameState, CareerState, Turn, Stats, Skill, SupportCard, Event, Race, CMSpec (pydantic v2, frozen)
  device/          # Device port + adapters: adb_mumu, adb_bluestacks, scrcpy_stream, steam_window
  perception/
    detect/        # YOLO (ONNX/OpenVINO) UI-element detector
    ocr/           # PaddleOCR (ONNX) + digit-specialized model; field-level validators
    classify/      # screen classifier, button-state classifier, mood/condition icons, bond-gauge colors
    match/         # template + feature matching, portrait matcher, fuzzy text matching (rapidfuzz)
    readers/       # typed readers: TrainingScreenReader, EventReader, SkillListReader, RaceListReader...
  navigation/      # screen graph + state machine (or MaaFramework pipelines), popups/interrupts handler
  policy/
    value/         # training value model, stat utility curves, rating model
    planner/       # career planner (race schedule, rollout/MCTS lookahead)
    events/        # event resolver
    skills/        # skill valuation + knapsack purchaser (sim-backed)
    scenarios/     # plugins: ura, unity_cup, make_a_new_track, grand_live, (grand_masters stub)
    trainees/      # per-trainee overrides (objectives, quirks, restricted training)
  sim/             # race-sim wrapper, career simulator for rollouts
  meta/            # hands-off orchestrator: TP, legacy pick, deck, friend card, veteran mgmt, dailies, CM
  data/            # scraper, catalogs (versioned JSON/SQLite), patch-diffing
  supervisor/      # watchdog, recovery playbooks, emulator/game lifecycle, scheduling windows
  telemetry/       # structured logs, run DB (SQLite), anomaly screenshots, metrics
  ui/              # FastAPI backend + small React/Svelte dashboard on 127.0.0.1
  cli/             # typer CLI: run, calibrate, replay, label, bench, scrape
tests/             # unit, golden-screenshot, replay, property-based
tools/             # labeling (Label Studio export), dataset builder, model training/export scripts
docs/              # ADRs, blueprint analysis, runbooks, this prompt
```

**Core loop (every tick):** `capture → perceive → build GameState (with confidence) → decide → act → verify`.
- **Verify-after-act is mandatory**: every action declares its expected next screen/state; if not reached within a timeout, hand off to recovery.
- **Low-confidence perception never acts.** Re-capture (up to N), then fallback reader, then recovery.

## 6. Perception spec

- **Screen classifier** (tiny CNN or YOLO-cls) over every known screen: career home, training select, event dialog, race list, race result, skill shop, inspiration, goal fail, alarm-clock prompt, shop, TP prompt, maintenance, connection error, title, CM lobby, CM race, etc. Unknown-screen class → recovery.
- **Detector** for elements: training tiles, support-card icons on tiles (type + bond-gauge color: blue/green/orange/max), hint "!" badges, rainbow/friendship indicators, director/reporter/scenario NPCs, buttons, energy bar, mood icon, condition icons, turn counter.
- **OCR fields with validators**: stats (0–2000; monotonic within a turn), SP, displayed training gains per facility, failure %, energy, turn/date, fan count, goal text, event title, skill names/costs/hint levels. Each field has range checks + cross-checks (e.g., sum of gains vs. preview). Read the **displayed training gains directly** — don't rely only on formulas.
- **Event ownership**: portrait matcher to know which card/trainee owns the event → narrows DB lookup.
- **Dataset pipeline**: `tools/` auto-captures frames during runs, active-learning queue for low-confidence frames, Label Studio export, train → export ONNX → benchmark on OpenVINO → version models with checksums. Target ≥ 2,000 labeled frames across all scenarios and many trainees (fixes Umaplay's overfitting).

## 7. Navigation, interrupts & recovery

- Explicit **screen graph**: nodes = screens, edges = actions with expected destination. Path-find to any target screen from any known screen.
- **Global interrupt handlers** (checked every tick, priority-ordered): connection error/retry, maintenance notice, daily login/rewards, level-up, new-item popups, story-unlock prompts, data download, app update, "app stopped" dialogs.
- **Recovery playbooks** (escalating): back/close → navigate home via graph → restart app → restart emulator → wait & retry with backoff → notify (Discord webhook) and pause. Career state is persisted every turn so a restart resumes mid-career.
- **Watchdog** process separate from the bot; kills/restarts on hang or memory growth.

## 8. Career decision engine (the brain)

### 8.1 State model
Typed `CareerState`: date/turn, stats, caps, SP, energy, mood, conditions (good/bad), aptitudes, running style, skills owned + hints (with levels), support cards with bond values, scenario-specific state (Unity Cup spirit/team rank, MANT shop/coins, Grand Live performance/lessons…), goals, fans, race history, items.

### 8.2 Training value model
For each facility (and Rest / Recreation / Infirmary / Race / scenario actions), compute:

```
U(action) = Σ_stat w(stat, t, current, target, cap) · gain
          + V_bond(cards gaining bond, turns remaining until friendship training matters)
          + V_hint(hint skills × skill value from §8.5 × discount)
          + V_scenario(action)              # plugin-provided
          + V_future(energy, mood)          # value of resources for upcoming turns
          − Risk(failure%, energy, conditions)
```

- `w(...)` = **target-aware marginal utility curves** per stat (diminishing near target, hard/soft caps like UAT, sharp drop at scenario cap), derived from the build target (rating mode vs. CM-track mode).
- Bond is front-loaded (worth most early, ~0 once orange/max). Friendship (rainbow) training weighted by multiplier stacking.
- Weak-turn threshold per scenario (Umaplay idea): if best training is below threshold, prefer rest/recreation/race when energy/mood justify it.
- Summer camps, URA finals, scenario climaxes: plan energy so high-value turns are never wasted.

### 8.3 Lookahead planner
- Start with the greedy EV policy (M1), then add a **Monte Carlo rollout planner** using a career simulator calibrated from logged runs (training gains, card appearance probabilities by specialty priority, event outcomes). Rollouts ≤ 1 s budget on the laptop.
- Optional later: offline-tuned weights via Bayesian optimization (Optuna) over replayed/simulated careers to maximize final rating.

### 8.4 Race scheduler
- Mandatory goals first; then pre-plan optional races from the race DB by aptitude (A/S only unless configured), grade, fans, rival/epithet value, scenario bonuses, and opportunity cost vs. training (Umaplay "tentative race" idea).
- Consecutive-race penalty awareness; alarm-clock (retry) policy for goal races only.
- Skip race animations; read result; handle failures/retries.

### 8.5 Event resolver
OCR title → fuzzy match (rapidfuzz, scoped by owner portrait + scenario + deck) against the event DB → evaluate each option's outcomes with the **same utility function** (expected value over random outcomes; heavy penalty for bad conditions, energy loss before key turns) → pick. Handles event chains and character-specific overrides. Unknown event → safe default + screenshot + queued for DB update.

### 8.6 Skill purchasing
- Value each available skill as **expected length gain (bashin) from the race sim** on the target race set (rating mode: rating points per SP; CM mode: sim value on the CM track).
- Solve a **knapsack with dependencies** (white → gold, ○ → ◎, single-circle no rebuy), accounting for hint discounts.
- Timing: hold SP for late-career hints unless a skill is needed for upcoming goal races; final buy before career end.

### 8.7 Scenario plugins
Common `ScenarioPolicy` interface. Ship in this order: **URA Finale → Unity Cup → Make a New Track → Our Grand Concert (Grand Live)**, then a Grand Masters stub. Verify the current Global scenario list on GameTora at build time — the Global schedule moves fast.

### 8.8 Trainee overrides
Per-trainee YAML: objectives, restricted training quirks (e.g., Gold Ship), recommended style/distance, unique-skill notes, event overrides.

## 9. Champions Meeting module

1. **Ingest CM spec** (track, surface, distance, direction, season, weather, ground, league dates) from GameTora's CM page; cache per CM.
2. **Build planner:** from the owned roster + support decks + veteran parents, choose trainees with A+ aptitude for the surface/distance and the best style mix; use the sim to find **target stat lines and skill sets** for the track (incl. minimum stamina for the distance, debuff resilience).
3. **CM-mode careers:** run the career engine with CM utility weights and sim-driven skill buys; retain the best results, auto-lock them.
4. **Team selection:** pick the 3-uma team that maximizes simulated win rate against a sampled field (ace + supporting roles), respecting league rank limits (Open vs Grade — re-check current rules, they changed in 2026).
5. **League selection** during the selection window (configurable rule: maximize expected rewards given team strength).
6. **Round automation:** register, spend all daily entries, handle results, finals, claim rewards. Log every race result to refine team choice next round.

## 10. Hands-off meta loop (orchestrator)

Schedule-driven state machine running indefinitely within configured play windows:
- **TP management:** natural regen, then items, then free-carat refills under a daily cap (config).
- **Career setup:** trainee choice (by goal: CM ace / parent farming / fan farming / missions), **legacy selection** (score owned + rental veterans by sparks: blue stat, pink aptitude, green unique, white skill vs. target), **deck preset**, **friend/guest support card** search with follow/refresh logic.
- **Post-career:** save veteran, auto-lock by rating/spark score, auto-transfer/clean low-value veterans before storage fills (never delete locked).
- **Dailies:** Team Trials, daily races, Legend races, missions, gifts, shop policies, event roulette/prize derby.
- **Modes:** `rating`, `cm`, `parent_farm` (maximize sparks), `fan_farm`, `missions`.

## 11. Data layer

- Scraper for GameTora (supports, skills, events, races, trainees, CM history) with caching, rate limiting, and **schema validation**; output versioned catalogs in `data/catalog/<date>/`.
- **Patch diffing:** on game update, detect new cards/events/skills, report gaps, and keep the bot running with safe defaults.
- Never hardcode game data in code.

## 12. Configuration & UI

- `config/*.yaml` validated by pydantic; presets for trainee, deck, scenario, mode, CM, schedules, resource policy. Hot-reload safe values.
- Local dashboard (FastAPI + websocket): live frame with detection overlays, current state, decision breakdown per option (show the utility terms), run history, rating trends, CM results, pause/resume/kill. Global kill-switch hotkey.
- Discord webhook notifications: career done (with rating/result card), errors, escalations, CM results.

## 13. Observability

- Structured JSON logs (structlog) with run/career/turn IDs.
- SQLite run DB: every turn's state, options, utilities, chosen action, outcome → feeds calibration and tuning.
- Auto-save screenshots on low confidence, unknown screen, recovery, and every career result.
- `umabot report` CLI: success rate, mean rating, MTBF, top failure screens.

## 14. Testing & quality gates

- **Golden screenshot suite:** ≥ 500 labeled frames per supported scenario; every reader tested against it (CI blocks on accuracy regressions).
- **Replay harness:** recorded runs (frames + expected actions) replayed offline through the full stack.
- **Career simulator benchmarks:** fixed trainee/deck/parent sets; track mean/variance of final rating per commit.
- **Fault injection:** random popups, dropped frames, latency spikes, app kills during the replay harness.
- **Live soak test:** 48 h unattended before calling any milestone done.
- Tooling: Python 3.11+, `uv`, `ruff`, `mypy --strict`, `pytest` (+ `hypothesis`), ≥ 85% coverage on `policy/` and `perception/readers/`, pre-commit, GitHub Actions (private repo).

## 15. Engineering standards

- Small, pure, typed functions; domain logic has zero I/O. Dependency injection for Device/Clock/RNG (deterministic tests).
- ADRs in `docs/adr/` for every major decision (MaaFramework vs. custom nav, OCR engine, sim integration).
- No magic numbers — every weight/threshold lives in config with a comment and a unit.
- Commit per logical change with clear messages; keep the repo private.

## 16. Milestones (each ends with passing tests + a short demo log)

| # | Milestone | Exit criteria |
|---|---|---|
| M0 | Research & ADRs | `docs/blueprint_analysis.md`, ADRs, repo skeleton, CI green |
| M1 | Device + capture + calibration | Stable ≥ 10 fps capture from MuMu, normalized taps, calibrate command |
| M2 | Perception v1 | Screen classifier + training-screen reader hit §1 accuracy on golden set |
| M3 | Navigation + recovery | Screen graph, interrupts, playbooks; survives fault injection |
| M4 | URA greedy career | Full URA career unattended, events + races + skills |
| M5 | Data layer + event resolver + sim-backed skills | Unknown-event rate < 2%; skill buys sim-valued |
| M6 | Planner v2 (rollouts) + tuning | Rating ≥ greedy + measurable gain on benchmark set |
| M7 | Meta loop | 48 h soak: TP, legacy, deck, friend card, veterans, dailies |
| M8 | Unity Cup → MANT → Grand Live plugins | Each passes benchmark + soak |
| M9 | Champions Meeting module | Auto build → register → all entries → rewards for a full CM |
| M10 | Dashboard, notifications, Steam backend, polish | Docs/runbooks complete |

## 17. How to work (instructions to Claude Code)

1. Start with **M0**. Clone and analyze the blueprints, then present the plan + ADRs and confirm the target backend (MuMu) before writing core code.
2. Work milestone by milestone; don't start the next until exit criteria pass. Keep a `docs/PROGRESS.md` checklist updated.
3. When you need real game screenshots, labeled data, or in-game facts you can't verify, **say exactly what you need** (e.g., "capture 30 frames of the Unity Cup race-select screen with `umabot capture --screen unity_race_select`") instead of guessing.
4. Never fake perception with hardcoded coordinates as a permanent solution; temporary stubs must be marked `# TODO(perception)` and tracked.
5. Prefer the simplest design that meets the targets; add complexity (rollouts, Bayesian tuning) only when benchmarks show it pays.
6. At the end of each milestone, report: what shipped, metrics vs. targets, known gaps, next step.
