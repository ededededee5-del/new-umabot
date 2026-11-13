# Blueprint 02: UAT (meta loop) and samsulpanjul (Steam PC loop)

Read-only study, 2026-11-12. Nothing was run. Training-decision logic is already covered in
`docs/research/logic-survey/01-training.md` (§E2 samsulpanjul, §E7 UAT) and is not repeated here.

Labels: **FACT** = read in the code (file:line given). **OPINION** = my judgement for Umabot.

Path prefixes used below:

| Prefix | Repo | Licence (INDEX.json) | Platform |
|---|---|---|---|
| `T\` | `uma_ref\A\TomerGamerTV__UAT-Global-Server` | none, ideas only | Android emulator over ADB, 720×1280 |
| `SH\` | `uma_ref\A\shiokaze__UmamusumeAutoTrainer` (root) | none | ADB, CN |
| `BA\` | `uma_ref\A\BrayAlter__UAT-Global-Server` (Global port) | none | ADB |
| `S\` | `uma_ref\A\samsulpanjul__umamusume-auto-train` | custom, no grant, ideas only | **Steam PC 1920×1080** + emulator |
| `F\` | `uma_ref\A\frnzwill21__UAT-Lifecycle-Remaster` | custom | Steam PC / ADB. Despite the name it is a **samsulpanjul fork**, not a UAT fork (same file tree). |

Supply-chain note (FACT): UAT's README says a former maintainer shipped "sloppy spyware" in the Global fork and
TomerGamerTV forked to remove it (`T\README.md` credits section; `T\CHANGELOG.md` 28/12/2025). Another reason to never run these repos.

---

## 1. UAT's hands-off meta loop

### 1.1 Shape (FACT)

UAT is not a state machine with explicit transitions. It is a **screen-classifier → handler table** loop:

1. `Scheduler.init` (`T\bot\engine\scheduler.py:69-105`) polls the task list every 1 s and starts one `Executor` thread at a time.
   Task modes: ONE_TIME, CRON_JOB, LOOP, TEAM_TRIALS, FULL_AUTO (`T\bot\base\task.py:13-19`). LOOP and FULL_AUTO flip a finished task back to PENDING so it reruns forever (`scheduler.py:78-98`).
2. `Executor.run_work_flow` (`T\bot\engine\executor.py:143-361`): launch app, then every 0.5 s: screenshot → `detect_ui` → `before_hook` → handler → `after_hook`.
3. `detect_ui` (`executor.py:88-114`) template-matches **all** known screens **in parallel threads and takes the first that finishes**. The list order in `T\module\umamusume\asset\ui.py:78-90` is not a priority. Each screen is "these templates present, these absent" (`executor.py:116-141`).
4. Handlers: dict `screen → function` (`T\module\umamusume\manifest.py:18-72`). Unknown screen → `script_not_found_ui`.
5. All modal dialogs share one screen, `INFO`. `script_info` OCRs the dialog title and fuzzy-matches it against a 48-entry `TITLE` list (`T\...\cultivate_task\info.py:43-94, 97-133`), then a long `if title == ...` chain decides the click (`info.py:142-652`).

OPINION: the "title OCR → table" idea for dialogs is good and cheap. Parallel first-wins classification is a bug
source (two screens can match; the winner is random). Umabot should classify with a fixed priority order and require exactly one match.

### 1.2 Starting a career (FACT)

| Step | What UAT does | Where |
|---|---|---|
| Home → career | Click fixed point `TO_CULTIVATE_SCENARIO_CHOOSE`; if a career just finished in FULL_AUTO, reset per-run state first | `cultivate.py:919-931` |
| Scenario | Look for the scenario banner template; swipe right up to N times; fail the task if not found | `cultivate.py:934-951` |
| Trainee | **No choice.** Clicks Next on whatever was last picked. The web UI field is a disabled "Use Last Selection" | `cultivate.py:954-955`; `T\web\src\components\TaskEditModal.vue:44-50` |
| Legacy/parents | Either keep last parents (`use_last_parents`) or press Auto Select → tick "Include guest" → Confirm → Next. Fixed coordinates | `cultivate.py:958-971`; `T\...\asset\point.py:8-9`; dialog title "Auto Select" handled at `info.py:640-647` |
| Deck | **No choice.** Uses the last deck. Only checks whether the friend slot is empty | `cultivate.py:974-979` |
| Friend/guest card | 18 cycles of: OCR each visible card's level and name, accept if `level >= wanted` and name similarity > 0.7, else scroll down ×3, up ×3, then press Refresh. Aborts if the "Borrow" header disappears | `cultivate.py:982-1024`; `T\...\parse.py:627-663` |
| Follow | **Not implemented.** No follow/unfollow logic anywhere | grep, no hits |
| Final check | Click Start | `cultivate.py:1027-1028` |
| Resume | If the home screen shows the gift icon, it decides between Team Trials and career by **one pixel colour** at (456,67), then clicks "resume career" | `T\module\umamusume\hook.py:131-190` |

The README tells users to pick trainee, legacy and deck by hand once before the first run (`T\README.md`, "Game Settings" §2).

### 1.3 TP recovery: items vs carats (FACT)

- Option `allow_recover_tp`: 0 = never, 1 = drinks only, 2 = drinks **or carats** (`TaskEditModal.vue:52-59`; `T\module\umamusume\task.py:84`).
- "Confirm" title (the "not enough TP" prompt) → click `TO_RECOVER_TP` (520,830) unless option is 0 (`info.py:142-150`, again at `:578-583`).
- "Recover TP" dialog (`info.py:153-174`): if the drink icon template is visible, click `USE_TP_DRINK` (610,320); else if option == 2, click `USE_CARROT_RECOVER_TP` (610,180), then "+" (520,670) and confirm (525,920). Points in `T\...\asset\point.py:110-118`.
- Root behaves the same (`SH\...\info.py:144-167`, "钻石" = carats). The root's TODO says it never considered running out of carats either.

Hazards (FACT → OPINION):
- The decision is **coordinate-based**. The carat row sits 140 px above the drink row. Any layout change, or a drink row that scrolled, sends the click to the carat row. Nothing re-reads the cost before confirming.
- **Any** dialog whose OCR title is "Confirm" is treated as the TP prompt (`info.py:143`). A different "Confirm" dialog with a carat cost gets clicked at (520,830).
- There is one click-level veto, `safety_dont_click` (`T\bot\conn\u2_ctrl.py:160-167`): if the click lands in a box and a template ("Support Formation") is on screen, the click is dropped. Good pattern, wrong target.

How Umabot makes sure carats are never touched (OPINION, defence in depth):
1. **Click-layer carat guard.** Before every click, if a modal is open, scan the modal for the carat icon and for carat words ("Carat", "Jewel" in OCR). If found, only a click whose target matched the Cancel/Close template is allowed; everything else is refused, the frame is saved, and the bot pauses. This lives in the input adapter, below all game logic, so no handler can bypass it. (UAT's `safety_dont_click` shows where it goes.)
2. **No bare-coordinate clicks inside dialogs.** Every dialog button is found by template plus label OCR in the same frame.
3. **TP refill whitelist.** Use only a row whose item icon matches the TP-drink template **and** whose own "Use" button is in the same row box. Then on the confirm dialog, read the item name and "x N → x N-1" line; if it doesn't say the drink, Cancel + pause.
4. **No title overloading.** One dialog title → one handler; unknown titles → stop (never UAT's ESCAPE guess, `info.py:117-129`).
5. **Config has no "use carats" option at all**, not even a hidden one. A unit test asserts no code path names a carat button.
6. Keep the game's confirmation pop-ups **on** (samsulpanjul tells users to turn them all off, `S\README.md:73`). OPINION: whether carat purchases can skip confirmation is unverified; check in game.

### 1.4 Crash / disconnect / update / maintenance (FACT)

| Event | Detection | Playbook | Where |
|---|---|---|---|
| Frozen or black game | Watchdog thread every 30 s compares a 137×244 grey thumbnail; mean diff < 1.0 **or** brightness < 8 counts as "unchanged" | After 3 strikes (~90 s): block input, `am force-stop` the game, relaunch, set `trigger_decision_reset` | `executor.py:165-292`; threshold `T\bot\base\runtime_state.py:9-10` |
| Click loop | Same click name 11 times (2 different clicks reset the count) | Android HOME key, relaunch app, reset decision state | `u2_ctrl.py:112-158, 325-337` |
| No recognition progress | 10 s without OCR/template activity | Drop cached screen and decision flags, re-decide | `T\bot\recog\timeout_tracker.py:7-54`; `executor.py:296-303`; `hook.py:194-223` |
| Connection Error | Dialog title | Click (383,840) "reconnect" | `info.py:175-176` |
| Network Error | Dialog title | Click confirm | `info.py:192-193` |
| Data Update / Data Download | Dialog title | Click (383,840) | `info.py:177-180` |
| Date Changed (daily reset) | Dialog title | Click (383,840) | `info.py:181-182` |
| Logged in elsewhere | "Session Error" title | **Stop the scheduler** | `info.py:648-652` |
| Maintenance | **Not handled** | — | grep, no hits |
| ADB dead | Health checks at start | `adb reconnect`, `taskkill /F /IM adb.exe /T` (kills every adb on the PC), restart server, wait 60 s | `T\main.py:65-153, 113` |
| Python leaks | — | After **every** task end the process re-launches itself (`UAT_AUTORESTART=1`) and reloads saved tasks | `T\bot\base\purge.py:50-71`; `executor.py:338-361` |

Mid-career resume relies on the game's own "Resume career" prompt (`hook.py:131-190`). UAT does **not** persist the
turn state; after a restart it re-reads everything from screen.

### 1.5 Scheduling windows (FACT)

- `start_time = 0`, `end_time = 24` are module globals in `T\main.py:47-48`; users edit source. Whole hours only (`main.py:442-450`).
- `time_window_enforcer` thread (`main.py:479-529`): leaving the window → random wait 16-188 s, save tasks, set `INPUT_BLOCKED`, **force-stop the game**. Entering → another random 16-188 s wait, reset paused tasks, restart. A per-day random offset (16-188 s) is added to the next start (`main.py:50-51, 471-476, 525`).
- README: "Do not run this 24/7. It looks suspicious." (`T\README.md`, Safety).

OPINION: copy the idea (window + daily jitter + close the game outside the window), but use minutes, multiple windows,
a daily runtime cap, and finish the current career turn safely before stopping (UAT stops mid-anything).

### 1.6 Claw machine, post-career, Team Trials (FACT)

- **Claw machine**: hold the button a fixed **1888 ms** (`cultivate.py:1408-1411`). No aiming.
- **Post-career** (`cultivate.py:1417-1441`): click Learn Skills, buy by priority list, repeat until nothing bought, then Complete. Optional manual mode blocks on a web prompt or `input()` (`:1443-1531`). Then confirm through result screens, factor screen (`parse_factor`, `:1987-1992`), rating updates.
  **No** veteran locking, transfer or storage clean-up.
- FULL_AUTO alternates careers with Team Trials via `do_tt_next` and a rule table (`hook.py:53-123`).

### 1.7 Task queue and persistence (FACT)

- Tasks live in memory. On stop / window close / task end they are written to `userdata/saved_tasks.json` and
  `scheduler_state.json`, then read back and **deleted** on start (`purge.py:188-312`). Finished one-time tasks are dropped.
- Single instance via `userdata/instance.lock` with PID check (`purge.py:74-121`). Every error path is `except: pass`, so the lock never actually blocks.
- Click/watchdog counters persisted to `userdata/runtime_settings.json` (`runtime_state.py:63-93`).

### 1.8 Root and BrayAlter differences (FACT, meaningful only)

- shiokaze root: 18-line `main.py`; no watchdog, no repetitive-click recovery, no time window, no self-restart (`SH\bot\engine\executor.py` is 144 lines vs 362). It has a `check_update.py` that runs `git fetch` and compares hashes.
- BrayAlter: Global strings and the ADB health check/recovery (`BA\main.py:26-74`), same 144-line executor, no schedule window, `allow_recover_tp` treated as a bool (`BA\...\info.py:121, 480`).
- So **all** the hands-off reliability (watchdog, click-loop recovery, schedule, self-restart, task persistence) is TomerGamerTV-era code.

---

## 2. UAT stat caps and hint comparison (FACT)

Per training, after all bonuses, against the user's `expect_attribute` target for that stat (`cultivate.py:747-770`):

| current / target | Score multiplier |
|---|---|
| > 95% | ×0 (hard cap) |
| ≥ 90% | ×0.7 |
| ≥ 80% | ×0.8 |
| ≥ 70% | ×0.9 |

- Default targets are 9999 (`TaskEditModal.vue:1790`), so caps are **off unless the user sets them**; README calls the hard cap a last resort (`T\README.md`, Stat Caps).
- Extra: in Senior year (date 49-72) the current **highest** stat's score is ×0.9 (`cultivate.py:795-808`).
- Failure compensation ×(1 − fail%/100) (`:721-730`); Wit energy tweaks (`:732-745`).

**Hint comparison** (FACT): two places.
1. Training: flat `w_hint` bonus if the hint icon is on that training (`cultivate.py:660-667`); weights per period from `score_value` (`:508-517`).
2. Skills: hint level (1-5) is read by a pixel colour probe then templates (`parse.py:1090-1121`). Within one user priority tier, skills are sorted by **higher hint level first** (cheaper), then bought while SP lasts (`cultivate.py:1680-1709`). Gold skills disable their white predecessor (`:1641-1643, 1700-1705`).

OPINION: the ratio ladder is a crude but useful guard; Umabot should apply it as a smooth penalty on **marginal value**
(gain beyond target ≈ 0) rather than on the whole training score, because a capped stat training still gives bond and
other stats. Hint sorting is a sensible tie-breaker; real skill choice should use SP-per-value.

---

## 3. samsulpanjul: Steam PC capture and input

### 3.1 Capture and input (FACT)

| Topic | What it does | Where |
|---|---|---|
| Window | `pygetwindow` title exactly "Umamusume"; fallback to a configured emulator title | `S\main.py:68-90` |
| Foreground | Minimize then restore to bring it forward; no `SetForegroundWindow`. Needs primary monitor, fullscreen | `S\main.py:108-114`; `S\README.md:79-81` |
| Size check | Refuses below 1920×1080; above it, sets up a crop+scale mapping to a virtual 1920×1080 (centre crop to 16:9, uniform scale) | `S\main.py:105-118`; `S\utils\pyautogui_actions.py:12-87` |
| Capture | `mss` grabs the **window rectangle on screen**, BGRA→RGB, then crops the requested region and rescales. Needs the window visible and unoccluded | `pyautogui_actions.py:144-198` |
| Frame cache | One global cached frame, flushed after every click/swipe | `pyautogui_actions.py:143-176`; `S\utils\device_action_wrapper.py:91, 107` |
| Game area | Portrait game view is `GAME_WINDOW_BBOX = (155, 0, 955, 1080)` in the 1920×1080 frame; all regions are offsets from it | `S\utils\constants.py:31-47` |
| Click | `pyautogui.click` with ±5 px jitter, 0.225 s move duration, then fixed 0.35 s sleep. Moves the **real cursor** | `device_action_wrapper.py:19-21, 60-93`; `pyautogui_actions.py:89-95` |
| Swipe | moveTo → mouseDown → moveTo → mouseUp | `pyautogui_actions.py:97-109` |
| Timing | Every sleep × `sleep_time_multiplier` | `S\utils\tools.py:15-20` |
| Admin | If the game runs as admin the bot must too (Windows blocks input to elevated windows) | `S\readmes\FAQ.md:25` |
| Start/stop | Global hotkey F1 (F2… for more instances), web UI on 127.0.0.1:8000+ | `S\main.py:146-186` |

### 3.2 Loop, recovery, config (FACT)

- No meta loop. User starts it on the **career lobby screen**; it ends at Complete Career (`S\README.md:72-76`).
- `career_lobby` (`S\core\skeleton.py:90-385`), every ~1 s: match a small template set in one frame, act on the **first** hit in this order:
  event choice → inspiration → Next → Next2 → Cancel (unless a clock icon shows = lost race, then wait) → Retry → claw machine → OK → Unity buttons → Tazuna hint (= career home). Only on the home screen does it read state and decide (`:206-320`).
- State sanity: if the turn text can't be read, retry instead of acting (`:224-226, 399-402`).
- Stuck: `non_match_count > 20` (≈ 20-40 s without any known button) → stop; reason FINISHED if a Complete Career button is visible, else STUCK (`:109-115`).
- `stop_bot` raises `BotStopException`, plays a sound, sends a Discord webhook (`device_action_wrapper.py:35-55`; `S\utils\webhook.py:22-34`). Progress webhooks at year milestones (`S\utils\notifications.py:5-47`). Optional stop at configured turns (`skeleton.py:404-417`).
- Claw machine: OCR the speed label (NORMAL/FAST/SUPER), GrabCut the plushie three times, find its centroid, hold for `distance / speed` seconds (`S\core\claw_machine.py:11-63`). Can be disabled → stops for manual play (`skeleton.py:164-168`). Crashes if OCR reads anything else (`list.index`, `:62`).
- Config: one flat JSON (`S\config.template.json`) with ~50 keys plus a nested `training_strategy` (`timeline`, `stat_weight_sets`, `risk_taking_sets`, `action_sequence_sets`, `target_stat_sets`, `templates`), plus `event.event_choices`, `race_schedule`, `skill`. Presets live in `config/` and are edited in the web UI.

### 3.3 Running unattended (FACT → OPINION)

FACT: one career per start, no TP, no career setup, no restart, no crash handling. `auto_misc.py` (CM/TT/Legend races) is a
separate script that clicks any Next/Confirm/OK/Close/Retry it sees (`S\auto_misc.py:245-253`), and the README says
`--cm` "will use 30 carat for last race" (`S\README.md:108`).
OPINION: samsulpanjul is a good reference for Steam geometry and a clean "first button wins" turn loop; it is not a
reference for unattended running.

---

## 4. Stuck detection and global interrupts (comparison)

| | UAT (TomerGamerTV) | samsulpanjul | frnzwill21 |
|---|---|---|---|
| Unknown screen | OCR keyword sniffing ("goal", "result"…), then Next template, then a blind click at (719,1) (`cultivate.py:1836-1976`) | Count +1, keep looping (`skeleton.py:206-209`) | Same as samsulpanjul |
| Unknown dialog | Lower OCR threshold, then click ESCAPE point (`info.py:117-129`) | Not modelled | — |
| Frozen frame | 3×30 s thumbnail diff → restart game (`executor.py:165-292`) | Not detected | Not detected |
| Click loop | 11 same-name clicks → HOME + relaunch (`u2_ctrl.py:144-158`) | `auto_misc` only: 20 same clicks → quit (`auto_misc.py:220-224`) | — |
| No progress | 10 s recognition timeout → re-decide (`timeout_tracker.py`) | > 20 non-matches → stop | > 20 → 3 centre clicks, then **kill game + shut down PC** |
| Escalation end | Never stops; restarts forever | Stop + webhook | Shutdown |
| Interrupt order | `before_hook` (TT rules, resume prompts) → handler → `after_hook` (Aoharu, skip buttons, decision) (`hook.py:126-342`). Screen classification itself has no order | Fixed if-chain each tick (`skeleton.py:134-209`) | Lobby/career-complete checks first (`F\core\skeleton.py:125-128`), then samsulpanjul chain |

**frnzwill21 hazards (FACT)**:
- `F\core\skeleton.py:146-150`: after 3 failed "restarts" it runs `taskkill /F /IM UmamusumePrettyDerby.exe` **and `shutdown /s /t 60`** (powers off the PC).
- `F\core\lifecycle.py:200-218`: TP restore clicks `restore_btn`, then a **bare coordinate (764,161)**, "+" twice, OK. No check whether that row is carats.
- `F\core\lifecycle.py:147-192`: friend-card search is `while True` with refresh + OK, no limit.
- `F\core\skeleton.py:185-195`: a lost race always presses Try Again (alarm clock), no cap.
- Connection error → Retry/OK → Title Screen → tap centre ×3 → wait for lobby (`F\core\lifecycle.py:245-340`): the only title-screen playbook in this set, worth copying as an idea.
- UAT: `taskkill /F /IM adb.exe /T` (`T\main.py:113`) kills other tools' adb too. Not relevant to Steam but same smell.

---

## 5. What Umabot should take, avoid, and reuse

### 5.1 Take (ideas, OPINION)

| # | Idea | From | Umabot shape |
|---|---|---|---|
| 1 | Dialog title OCR → handler table | `T\...\info.py:43-133` | Modal detector + title OCR + fuzzy match → **one** handler per title; unknown title → stop + save frame |
| 2 | Click-level veto | `u2_ctrl.py:160-167` | Carat guard in the input adapter (§1.3) |
| 3 | Frozen-screen watchdog with thumbnail diff + brightness | `executor.py:165-292` | Separate watchdog; but escalate: Esc/back → graph home → restart game via Steam → pause + notify. Never infinite |
| 4 | Same-action repetition counter | `u2_ctrl.py:112-158` | Count (screen, action) pairs; 3-5 repeats with no screen change → recovery step |
| 5 | Recognition timeout → reset decision state | `timeout_tracker.py`; `hook.py:194-223` | Per-turn decision is recomputed from a fresh read after any recovery |
| 6 | Play window + daily random offset + close game outside window | `T\main.py:442-529` | Config windows (minutes), daily cap, jitter, finish turn first |
| 7 | "Logged in elsewhere" → stop | `info.py:648-652` | Session-error dialog → pause, notify; never auto-relogin |
| 8 | Friend card search: OCR name + level, scroll, refresh, give up | `cultivate.py:982-1024` | Bounded refreshes, fallback to best available, log what was chosen |
| 9 | Save tasks on stop, reload on start | `purge.py:188-312` | Persist meta state **and** career turn state every turn (master prompt §7) |
| 10 | Stop with reason + webhook + progress milestones | `S\utils\webhook.py`, `notifications.py` | StopReason enum feeding the desktop app and an optional webhook |
| 11 | State sanity: unreadable turn → re-read, don't act | `S\core\skeleton.py:224-226` | Matches our "never guess" rule |
| 12 | Claw machine aiming by plushie centroid and claw speed | `S\core\claw_machine.py` | Optional; a fixed hold (UAT) is an acceptable fallback since the prize is minor |
| 13 | Steam 1920×1080 crop/scale mapping to a virtual canvas | `S\utils\pyautogui_actions.py:12-87` | Normalised coords against a detected game viewport (master prompt §2) |
| 14 | Title-screen recovery path | `F\core\lifecycle.py:245-340` | Graph node "title" → tap → wait for home with timeout |
| 15 | Hint-level sort for skills; stat-cap ladder | `cultivate.py:747-770, 1680-1683` | As tie-breakers inside a value model |

### 5.2 Avoid (FACT bugs/hazards, OPINION on why)

- Any carat path: UAT option 2 (`info.py:160-171`), samsulpanjul `--cm` 30 carats (`S\README.md:108`), frnzwill21 coordinate refill (`F\core\lifecycle.py:207`).
- Generic "click any Confirm/OK" loops (`S\auto_misc.py:245-253`; `F\core\lifecycle.py:128, 190, 215`). These are how carats get spent.
- Overloaded titles ("Confirm" = TP, `info.py:143`) and blind fallback clicks ((719,1), ESCAPE, screen centre).
- Parallel first-wins screen classification (`executor.py:99-107`) and one-pixel mode decisions (`hook.py:144-162`).
- Destructive system commands: `shutdown`, `taskkill` of anything but our own child process (`F\core\skeleton.py:148-150`; `T\main.py:113`).
- Unbounded loops (`F\core\lifecycle.py:163`; `T\...\parse.py:629`), `except: pass` everywhere (UAT), blocking `input()` in the bot thread (`cultivate.py:1505`).
- Restarting forever without notifying; restarting the whole process after each task as a leak fix.
- Telling the user to disable confirmation pop-ups (`S\README.md:73`).
- **ToS-risk behaviour**: 24/7 running (UAT warns itself), Team Trials/CM automation loops, auto-spending alarm clocks without a cap, real-cursor input while the user works. Umabot: windows and daily caps on by default, alarm-clock cap per career, and pause on user mouse activity.

### 5.3 Steam input design notes (OPINION, from samsulpanjul's constraints)

- samsulpanjul proves the Steam client accepts plain `SendInput` mouse clicks on a foreground fullscreen window at 1920×1080. It needs foreground and primary monitor because it uses screen-coordinate `mss` and real cursor moves.
- For Umabot: capture with WGC/DXGI by window (works if occluded, not if minimised), click with `SendInput` after verifying the game is foreground; if not, pause rather than steal focus repeatedly. Same elevation as the game. Check the window client rect every tick; if it changed, recalibrate.
- Keep the 0.35 s post-click settle and frame-cache flush idea; prefer "wait until the frame changes or timeout" over fixed sleeps.

### 5.4 Reusable as DATA (FACT what exists; OPINION on use)

| Data | Where | Use |
|---|---|---|
| Steam game viewport (155,0)-(955,1080) and region offsets | `S\utils\constants.py:31-47` | Starting values to verify on our client; ours should be auto-detected |
| Dialog title list (48 titles incl. Connection Error, Data Update, Data Download, Date Changed, Session Error, Recover TP, Auto Select) | `T\...\info.py:43-94` | Checklist of modals to template/fixture for the interrupt layer |
| Stat-cap ladder 70/80/90/95% → ×0.9/0.8/0.7/0 | `cultivate.py:757-768` | Default penalty shape, tunable |
| Scoring defaults (`score_value`, spirit-explosion weights, rest 48, summer 0.34) | `T\module\umamusume\task.py:86-112` | Already covered in logic survey; seed values only |
| `events.json` (1.9 MB), `races.json`, `race_list_everything.json`, `skills.json` | `S\data\` | Cross-check only. No licence grant; master.mdb + our own scrape stay the source of truth |
| `event_data.json`, `race.csv` (period → race ids) | `T\resource\umamusume\data\` | Same: cross-check only |
| Template PNGs (720×1280 for UAT, 1080p for samsulpanjul) | `T\resource\`, `S\assets\` | Do not copy; cut our own from fixtures (scale and licence) |
