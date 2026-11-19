# Restart M3: navigation and recovery — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Report:** [M3 report](../../milestones/r-m3-report.md) (written after the fact; Task 12 was not done as planned).

**Goal:** The bot moves between Career screens only by declared, verified actions, handles every known popup and
dialog, climbs a recovery ladder (back → home → restart the game via Steam → backoff → pause + notify) when stuck,
is watched by a separate watchdog process, persists each turn so a restart resumes mid-career, and survives fault
injection on a replay harness built from the recorded M2 sessions.

**Architecture:** A YAML screen graph (nodes = `Screen`, edges = one input with expected destinations and a timeout)
and a YAML dialog registry (title/prompt OCR or template → kind and action) drive a `Navigator` that acts only on
still, confident frames, verifies every arrival and handles interrupts in priority order (MaaFramework's
`next`/`on_error`/JumpBack model, ADR 0008). Failures go to a `Recovery` ladder with budgets kept in an SQLite run DB,
which also holds per-turn records (seen → intended → done). A `Bot` loop runs a policy (M3: hold or tour; M4 adds the
career policy) and writes a heartbeat that a parent `Watchdog` process checks. The replay harness turns a recorded
session into a game model (`ReplayGame`, a `Device` + game lifecycle) that only advances on inputs matching a graph
edge, injects faults on a simulated clock, and grades every run against the M3 exit criteria.

**Tech Stack:** Python 3.12, OpenCV, numpy, RapidOCR, rapidfuzz, pydantic v2, PyYAML, sqlite3, typer, pytest; Win32
(SendInput, WM_CLOSE, taskkill), PowerShell toast; computer use for the live steps.

**Spec:** [`docs/superpowers/specs/2026-11-12-restart-design.md`](../specs/2026-11-12-restart-design.md) (§2 targets, §5 row M3, §7 calls 2 and 3);
`docs/MASTER_PROMPT.md` §5 (core loop), §7, §13, §14, §16; ADRs `0002-never-spend-carats`, `0005-capture-and-input`,
`0006-perception`, `0008-navigation` (the brief calls it 0009), `0010-game-data` (the brief's "0011 data");
`docs/blueprint_analysis.md` §2–3; `docs/research/blueprints/02-uat-samsulpanjul.md` §1.4, §4–5,
`03-steve1316-autoderby.md` §1.5, §4.1, `04-maa-sim-data.md` §1.1, §4 (ideas only: steve1316 is GPL, UAT has no
licence); facts from `docs/milestones/r-m2-data.md`, `r-m2-golden.md`. Code on `restart`: `umabot/device`,
`navigation/actor.py`, `navigation/carat_guard.py`, `perception/classify/screens.py`, `perception/readers/`,
`perception/dataset.py`, `telemetry/log.py`, `cli/main.py`, `core/config.py`.

## Calls made while the owner was away

Each: the call, why, and the cost if it is wrong.

1. **M3 starts before M2's gate passes, in waves.** Tasks 1–4 touch no perception file and may start now. Tasks 5–6
   start after the in-flight M2 classifier/template fixes are merged (they edit `templates.toml` and `screens.yaml`).
   M3 is not called done until M2's golden gate passes (prompt §17.2). *Why:* the owner wants progress while away and
   wave A can't conflict. *If wrong:* new `Screen` members from M2 need edges; Task 6's loader check forces that.
2. **Escape is the only blind input.** The BACK rung presses Escape (never a click) on unknown or unregistered
   screens, at most twice, and never on a known Career turn or Home screen. *Why:* hard rule "never click an unknown
   screen"; Escape is the game's back/cancel (r-m2-data) and can't commit. *If wrong:* an Escape opens a quit prompt,
   which the registry cancels or a restart clears.
3. **Carat dialogs are dismissed with Escape, never a Cancel click**, then the frame is saved, the owner notified and
   the bot paused. *Why:* the guard refuses every click while a carat shows; a key can't spend. *If wrong:* the dialog
   stays open while paused; nothing is spent.
4. **Closing the game = WM_CLOSE, then `taskkill /F /PID <pid>` of the verified game window's process only** (never
   `/IM`, never another program); launching only via `steam://rungameid/3224770`. *Why:* a hung game ignores
   WM_CLOSE; anti-goal "no killing other programs". *If wrong* (anti-cheat blocks termination): RESTART fails →
   backoff → pause + notify.
5. **Ladder and budgets:** BACK ×2 → HOME → RESTART → BACKOFF 120/240/480 s + RESTART → PAUSE; at most 3 restarts per
   hour, counted from run-DB events so a watchdog restart doesn't reset the count; a "still recovering" warning at
   180 s. *Why:* design §2 (detect ≤ 30 s, recover ≤ 3 min or escalate) and "no endless restarts"; UAT restarted
   after ~90 s frozen, steve1316 allowed 3 retries per window. *If wrong:* earlier pauses; all values are config.
6. **Pause = notify, then exit with code 3**; the watchdog never restarts exit 3 (paused), 4 (owner moved the mouse)
   or 5 (stop key). Resume is `umabot run --resume`. *Why:* nothing runs unattended in an unknown state. *If wrong:*
   the owner wants an in-app resume button (M10).
7. **Commit edges (train, rest, recreation, infirmary, race entry, lesson, skill buy, event choice, concert start)
   never come from path-finding, and a commit dialog the bot didn't open in this run is cancelled.** *Why:* `go()` is
   menu navigation; spending a turn is a policy decision (M4); steve1316's close-don't-confirm after a resume. *If
   wrong:* one extra dialog open after a resume.
8. **Unverified registry entries** (Connection Error, Network Error, Date Changed, Maintenance, Session Error, Data
   Download, Update — titles from UAT's Global list, no real frame yet) **may only restart or pause, never click.**
   *Why:* a click on an unseen dialog is a guess. *If wrong:* a network blip costs a restart (~2 min) instead of a
   Retry tap; verified entries can tap once a real frame exists.
9. **Notifications:** a Windows toast via a fixed PowerShell script (text only in environment variables, no new
   dependency) plus `<run>/notifications.jsonl`; Discord only when the owner pastes a webhook URL (design §7 call 2).
   Claude never configures or sends a webhook. *If wrong:* no toast on this Windows build → the log still has it;
   switch to a toast library later.
10. **The replay harness is a game model built from recorded sessions.** Beats come from verified labels; an input
    advances only if it matches a graph edge (label and point) to the recorded next screen, so the recordings double
    as a graph-coverage check. Gate runs use **oracle perception** (the verified labels); real perception is run and
    reported, gated only on zero unsafe inputs, until M2 passes. *Why:* separates navigation bugs from perception
    misses (golden round 1 identified 86 % of screens). *If wrong:* navigation bugs that only real perception triggers
    show up in the live runs (Task 12) instead.
11. **After a simulated restart, replay resumes at the next Career-turn beat.** The game's real resume point is
    unverified; Task 12 step 4 records it and the harness rule follows. *If wrong:* replay restarts are a little easier
    than reality until then.
12. **Per-turn state lives in one SQLite run DB (`runs/umabot.sqlite`): seen → intended → done rows; any turn mismatch
    on resume pauses.** *Why:* prompt §13 run DB; a resume needs the turn and the last intent; a mismatch means a
    misread or another career. *If wrong:* an extra pause.
13. **Watchdog:** kill and restart the bot on no main-loop progress for 90 s (an F8 pause is exempt), RAM > 1,500 MB
    (prompt §2) or a crash exit; at most 3 restarts per hour, then pause + notify. A background heartbeat thread
    reports alive/paused/RAM but never progress, so a hung loop is still caught. *If wrong:* tune in config.
14. **Timeouts:** tap and Escape edges ≤ 30 s; Wait edges (loading) ≤ 120 s; an unknown screen that stays still 5 s
    starts recovery; an unknown screen that keeps changing (animations) waits for the edge timeout; pixels frozen 20 s
    while waiting → restart. *Why:* recordings show transition runs up to 28 s including human delays, loading ≤ 5 s;
    design §2's 30 s. *If wrong:* config values.
15. **M3's `run` holds at the turn screen (HoldPolicy); `tour` exercises navigation live without spending a turn.**
    *Why:* no decision engine until M4. *If wrong:* nothing; M4 replaces the policy.
16. **Claude runs every live check and the soak, never the owner** (owner's instruction), overriding the
    "ask the user for a soak" step of the `debug-stuck-run` and `milestone-gate` skills. M3's soak is a 2-hour live
    tour loop with a game kill every 30 minutes; the 48 h soak stays in M7 (design §6). *If wrong:* multi-day
    reliability is proven later, in M7.
17. **Fact D1, settled from data:** a ticked "Do not show again" box shows a green tick, an unticked one a grey tick
    (golden-b `f5af51ef2ada` → `6930fb7db822`); it arrived ticked in 1 of 17 Rest/Recreation/Infirmary dialogs, so
    the bot checks every time and unticks with up to two taps. *If wrong:* the fixture tests fail first.
18. **Dialog identity = green title-band OCR, or the prompt line above the buttons, or a template; single-line OCR
    (~40 ms) with fuzzy ratio ≥ 80; two matches = unidentified.** *Why:* steve1316/UAT title tables; multi-line OCR
    takes 6–7 s. *If wrong:* an unidentified dialog goes to BACK → pause, and gets registered.
19. **The event "Skip Off" toggle (Inspiration scenes flip it) is not handled in M3.** It changes event speed, not
    navigation; M4's event flow owns it. *If wrong:* slower events, no stall (the advance edge still works).

## Global Constraints

- All M1/M2 rules hold: Steam only; never spend carats (ADR 0002); one input path, `Actor` (`tap`, `confirm`, and
  M3's `back`); no code from `uma_ref` except MIT AkiraVD with attribution (steve1316, UAT, Umaplay, MaaFramework:
  ideas only, cited in comments); normalised coordinates; pydantic frozen types; YAML config with a unit on every value.
- Check = `.venv/Scripts/python tools/check.py` exits 0 after every task (ruff, format, mypy --strict, pytest).
- Never click on a frame classified `unknown`/`transition`, below `nav.min_confidence` (0.3), not still, or showing a
  carat. The only input allowed on such a frame is Escape (BACK rung, or dismissing a carat dialog).
- Every action declares its destination and is verified (prompt §5): one input per edge, re-sent at most `retries`
  times (default 1) and only when the screen is still the source and unchanged.
- Targets (design §2): an unknown or stuck screen detected ≤ 30 s; recovered ≤ 180 s or escalated; a crash resumes
  from the exact career turn.
- No endless loops: ≤ 3 game restarts and ≤ 3 watchdog restarts per hour, then pause + notify.
- The bot closes only the game (`UmamusumePrettyDerby.exe`, the game window's pid) and its own child; nothing else;
  never shutdown. It starts the game only with `steam://rungameid/3224770`.
- Commit edges run only on a policy's explicit request. A commit dialog not opened in this run is cancelled.
- Rest/Recreation/Infirmary confirms: "Do not show again" unticked (grey tick) before OK.
- Irreversible meta actions (game update, data download, new terms) → pause + notify (design §7 call 3).
- Live = `safety.dry_run: false` AND `--live`. **[LIVE]** steps are run by Claude through computer use (grant
  `umamusumeprettyderby.exe`); while the bot runs, Claude only takes screenshots or presses keys (a mouse move pauses
  the bot). `dry_run` goes back to `true` before any commit.
- `datasets/` is git-ignored; tests that need it are marked `replay` (or `golden`) and skip without it. The default
  `pytest` run injects clock, sleep and RNG; no test waits more than 2 s of real time.

## Review Focus

1. **A tap on a result box falls through to the next screen's button** (r-m2-golden notes). Expected: no second input
   until the destination is reached and still. Test `test_no_second_tap_while_screen_changes` in Task 7.
2. **The training screen opens with the last facility selected, so tapping it trains.** Expected: a "select" edge
   reads the selected facility first and refuses (no tap) when it is selected or unreadable. Tests
   `test_select_guard_refuses_selected_facility`, `test_guard_unsure_refuses` in Task 7.
3. **A commit dialog is on screen that the bot didn't open** (after a game restart, a watchdog restart, or recovery).
   Expected: Escape, never OK. Tests `test_commit_dialog_not_opened_by_us_is_cancelled` (Task 7),
   `test_resume_after_intent_cancels_commit_dialog` (Task 10).
4. **The game dies after every restart, or Steam never opens a window.** Expected: ≤ 3 restarts per hour (kept across
   bot restarts), backoff, then pause + notify; the watchdog doesn't restart a paused bot. Tests
   `test_restart_budget_pauses`, `test_restart_budget_survives_bot_restart` (Task 8),
   `test_watchdog_returns_paused_without_restart` (Task 3).
5. **The turn on screen after a resume is neither the stored turn nor the next one** (misread, another career).
   Expected: pause, nothing overwritten. Tests `test_reconcile_mismatch_is_unsure` (Task 4),
   `test_turn_mismatch_pauses` (Task 10).

## Order and parallel work

| Wave | Tasks | Needs |
|---|---|---|
| A | 1, 2, 3, 4 | nothing; independent of each other and of M2's open work |
| A' | 5 | M2's template/classifier fixes merged (both edit `assets/templates/templates.toml`) |
| B | 6, 7 | 6: Tasks 2, 5. 7: Tasks 1, 2, 5 |
| C | 8, 9 | 8: Tasks 1, 3, 4, 7. 9: Tasks 6, 7 |
| D | 10 | Tasks 3, 4, 7, 8 (may run beside 9) |
| E | 11 | Tasks 9, 10 |
| F | 12 | Task 11 and M2's gate PASS |

Tasks in one wave may run in parallel worktrees. Shared files: `umabot/core/config.py` and `config/umabot.yaml`
(Tasks 1, 3, 4, 7, 8 each append their own section; merge by keeping all of them), `umabot/cli/main.py` (Tasks 3,
10, 11 add commands), `pyproject.toml` (Task 6 only).

---

### Task 1: Escape key, game lifecycle and a reconnectable device

**Files:**
- Modify: `umabot/device/port.py`, `umabot/device/fake.py`, `umabot/device/steam/input.py`,
  `umabot/device/steam/device.py`, `umabot/device/steam/window.py` (`Win32.post_close`, `Win32.pid`),
  `umabot/navigation/actor.py`, `umabot/core/config.py`, `config/umabot.yaml`
- Create: `umabot/device/steam/lifecycle.py`, `umabot/device/handle.py`
- Test: `tests/device/test_fake.py`, `tests/device/steam/test_input.py`, `tests/device/steam/test_lifecycle.py`,
  `tests/device/test_handle.py`, `tests/navigation/test_actor.py`

**Interfaces:**
- Consumes: `Device`, `Frame`, `GameUnavailable`, `GameWindow`, `Win32`, `SendInputMouse`, `Actor` (M1).
- Produces:
  - `port.py`: `Key = Literal["escape"]`; `Device.key(key: Key, label: str) -> None`; `Device.last_click_t` now means
    the last click **or key**. `class GameLifecycle(Protocol)`: `running() -> bool`; `close() -> bool` (True when no
    game window is left); `launch() -> None`; `wait_window(timeout_s: float) -> bool`.
  - `fake.py`: `FakeDevice.keys: list[tuple[str, str]]`; `FakeLifecycle(running: bool = True, launch_ok: bool = True)`
    with counters `launches`, `closes`.
  - `steam/input.py`: `SendInputSender.key(vk: int) -> None` (KEYBDINPUT down/up); `SendInputMouse.press(key: str,
    label: str) -> None` runs every `click` check except `owns_point` (`VK = {"escape": 0x1B}`);
    `DryRunMouse.presses: list[tuple[str, str]]`; the `ScreenMouse` protocol gains `press`. `SteamDevice.key` calls
    it and sets `last_click_t`.
  - `steam/lifecycle.py`: `SteamLifecycle(cfg: GameConfig, api: Win32 | None = None, opener: Callable[[str], None] =
    os.startfile, kill: Callable[[int], None] = taskkill_pid, clock=time.monotonic, sleep=time.sleep, log=print)`.
    `close()`: no window → True; post WM_CLOSE; poll every 0.5 s up to `close_timeout_s`; still there → re-read
    `process_exe(hwnd)`, and only if it equals `cfg.exe_name` call `kill(pid)`; poll again; return whether it is gone.
    `taskkill_pid(pid)` runs `["taskkill", "/F", "/PID", str(pid)]`.
  - `handle.py`: `DeviceHandle(open_device: Callable[[], tuple[Device, Callable[[], None]]])` implements `Device` by
    delegation; `reconnect() -> None` (closes the old device, opens a new one; `GameUnavailable` propagates);
    `close() -> None`.
  - `Actor(..., clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep)` (the replay
    harness runs it on a simulated clock); `Actor.back(label: str) -> None`: waits for a fresh frame like `tap`, then
    `device.key("escape", label)`, with no carat refusal (module docstring: Escape only cancels or closes, ADR 0002).
  - `GameConfig`: `steam_app_id: int = 3224770`, `launch_timeout_s: float = 180.0` (s, launch → game window),
    `close_timeout_s: float = 10.0` (s, per close stage).

- [ ] **Step 1: Failing tests**

```python
def test_back_allowed_on_carat_dialog() -> None:
    dev = FakeDevice([CARAT], VP)
    actor(dev).back("cancel carat")
    assert dev.keys == [("escape", "cancel carat")] and dev.clicks == []

def test_launch_opens_the_steam_url() -> None:
    opened: list[str] = []
    SteamLifecycle(GameConfig(), api=FakeWin32(), opener=opened.append).launch()
    assert opened == ["steam://rungameid/3224770"]

def test_close_kills_only_the_game_pid() -> None:  # the window ignores WM_CLOSE
    assert lc.close() is True and api.close_posted == [HWND] and killed == [4242]

def test_close_never_kills_another_exe() -> None:  # the pid now belongs to notepad.exe
    assert lc.close() is False and killed == []
```
  Also: `test_fake_device_records_keys`; `test_press_runs_the_click_checks` (owner moved → `OwnerActivity`; game not in
  front mid-run → `OwnerActivity`; gate False → nothing sent; otherwise `sender.keys == [0x1B]`);
  `test_dry_run_press_records`; `test_back_waits_for_a_frame_after_the_last_input`; `test_close_posts_wm_close_first`
  (window gone after WM_CLOSE → `killed == []`); `test_wait_window_times_out` (fake clock: False after 180 s);
  `test_handle_reconnect_recalibrates` (first device windowed 1291×726, second 1920×1080 → after `reconnect()` the
  frame's viewport is the new one and the old close ran once: a relaunched game may come back windowed).
- [ ] **Step 2: Run** `.venv/Scripts/python -B -m pytest tests/device tests/navigation/test_actor.py -q`. Expected:
  FAIL (`ModuleNotFoundError: umabot.device.steam.lifecycle`, `AttributeError: ... 'key'`).
- [ ] **Step 3: Implement** the interfaces above.
- [ ] **Step 4: Check → 0.**
- [ ] **Step 5: Commit** `feat(m3): Escape key, game lifecycle and reconnectable device`.

### Task 2: Screen graph model

**Files:**
- Create: `umabot/navigation/graph.py`, `tests/navigation/graph_small.yaml`
- Test: `tests/navigation/test_graph.py`

**Interfaces:**
- Consumes: `Screen` (M2).
- Produces:
  - Actions (frozen pydantic): `Tap(template: str | None = None, at: tuple[int, int] | None = None, facility: str |
    None = None, pick: Literal["best", "top"] = "best")` with exactly one target (`at` in reference px; `facility` in
    `speed|stamina|power|guts|wit|selected`, resolved from `perception/readers/training.py` `FACILITY_CX`,
    `BUTTON_Y`; `pick="top"` = the topmost `find_all` hit); `Back()` (Escape); `Wait()` (no input; the game moves on).
  - `Edge` (frozen pydantic): `id: str`, `src: Screen`, `action: Tap | Back | Wait`, `dst: tuple[Screen, ...]`,
    `timeout_s: float`, `retries: int = 1`, `commit: bool = False`, `confirm: bool = False` (use `Actor.confirm`),
    `change: bool = False` (`dst` may be `src`; arrival = the frame changed), `opens: str | None = None` (dialog id
    this edge opens), `guard: str | None = None`, `arg: str | None = None`.
  - `GUARDS = frozenset({"facility_selected", "facility_not_selected", "infirmary_active"})`;
    `REGISTRY_SCREENS = frozenset({DIALOG, POPUP, CARAT_DIALOG})`; `LABEL_ONLY = frozenset({TRANSITION, UNKNOWN})`.
  - `class GraphError(ValueError)`; `ScreenGraph.load(path: Path, templates: Collection[str] | None = None, screens:
    Collection[Screen] = tuple(Screen), home: Screen = Screen.CAREER_TURN) -> ScreenGraph`; `edges_from(src) ->
    list[Edge]` (file order); `edge(id) -> Edge`; `between(src, dst) -> list[Edge]`; `path(src, dst) -> list[Edge] |
    None` (BFS over non-commit edges, `change` self-loops skipped, an edge reaches each of its `dst`, ties by file
    order, `src == dst` → `[]`); `needs_policy: frozenset[Screen]`.
  - YAML: `needs_policy: [screen, ...]` and `edges: [{id, from, tap: {...} | back: {} | wait: {}, to: [...],
    timeout_s, retries?, commit?, confirm?, change?, opens?, guard?, arg?}]`.
  - Validation, each a `GraphError` naming the edge or screen: duplicate id; unknown screen; empty `to`; `timeout_s`
    outside (0, 30] for Tap/Back or (0, 120] for Wait; `retries` outside 0..2; a Tap without exactly one target; a
    template not in `templates` (when given); an unknown guard; a commit edge that is Back or Wait; `confirm` on a
    non-Tap; a screen of `screens` (minus LABEL_ONLY and REGISTRY_SCREENS) without an outgoing edge; LOADING without a
    Wait edge; a screen (not in `needs_policy`, REGISTRY_SCREENS, LABEL_ONLY) with no `path` to `home`.

- [ ] **Step 1: Failing tests** on `graph_small.yaml` (screens: career_turn, training_preview, skill_list, loading,
  event_choice, dialog; edges: open_training, back_training, train (commit), open_skills, back_skills, boot_wait,
  choose_top (commit), rest (opens rest_confirm)):

```python
def test_path_skips_commit_edges() -> None:
    g = small()
    assert [e.id for e in g.path(Screen.TRAINING_PREVIEW, Screen.SKILL_LIST)] == ["back_training", "open_skills"]

def test_rejects_commit_back_edge(tmp_path: Path) -> None:
    with pytest.raises(GraphError, match="commit"):
        ScreenGraph.load(write(tmp_path, COMMIT_BACK), screens=SMALL)
```
  Also: `test_load_small_graph` (edge count and fields); `test_path_prefers_file_order`;
  `test_path_none_when_only_commit`; `test_between_lists_every_edge_to_dst`; `test_rejects_duplicate_id`;
  `test_rejects_unknown_template`; `test_rejects_tap_timeout_over_30`; `test_rejects_screen_without_edges`;
  `test_rejects_no_way_home`; `test_loading_needs_wait_edge`.
- [ ] **Step 2: Run** `.venv/Scripts/python -B -m pytest tests/navigation/test_graph.py -q`. Expected: FAIL
  (`ModuleNotFoundError: umabot.navigation.graph`).
- [ ] **Step 3: Implement.** **Step 4: Check → 0.** **Step 5: Commit** `feat(m3): screen graph model`.

### Task 3: Notifier, heartbeat and watchdog process

**Files:**
- Create: `umabot/supervisor/codes.py`, `umabot/supervisor/notify.py`, `umabot/supervisor/heartbeat.py`,
  `umabot/supervisor/watchdog.py`, `tests/supervisor/__init__.py`, `tests/supervisor/hang_child.py` (helper)
- Modify: `umabot/core/config.py`, `config/umabot.yaml`, `umabot/cli/main.py` (`watch`, `notify`; `_rss_mb` moves to
  `heartbeat.rss_mb`)
- Test: `tests/supervisor/test_notify.py`, `tests/supervisor/test_heartbeat.py`, `tests/supervisor/test_watchdog.py`,
  `tests/core/test_config.py`, `tests/cli/test_main.py`

**Interfaces:**
- Produces:
  - `codes.py`: `class ExitCode(IntEnum): OK = 0; CRASH = 1; PAUSED = 3; OWNER = 4; STOPPED = 5`;
    `NO_RESTART = frozenset({OK, PAUSED, OWNER, STOPPED})`.
  - `notify.py`: `Level = Literal["info", "warning", "pause"]`; `class Notifier(Protocol): def notify(self, title:
    str, body: str, level: Level) -> None`. `WindowsToast(run: Callable[[list[str], dict[str, str]], int] =
    run_powershell, log=print)`: runs the module constant `TOAST_PS` with `powershell -NoProfile -NonInteractive
    -Command`; title and body travel only in `UMABOT_TOAST_TITLE` / `UMABOT_TOAST_BODY` and are escaped inside the
    script with `[System.Security.SecurityElement]::Escape`; the toast uses Windows PowerShell's app id; errors are
    logged, never raised. `DiscordWebhook(url: str, post: Callable[[str, bytes, float], int] = post_json, timeout_s:
    float = 10.0, log=print)`: JSON `{"content": "**<title>**\n<body>"}` cut to 2000 chars; never raises.
    `LogNotifier(path: Path)`: appends `{t, level, title, body}` to `<run>/notifications.jsonl` (the app reads it in
    M10). `Notifiers(items: Sequence[Notifier], clock=time.monotonic, repeat_after_s: float = 600.0)`: fans out; the
    same (title, body) at most once per `repeat_after_s`; one failure doesn't stop the rest.
    `build_notifiers(cfg: NotifyConfig, run_dir: Path) -> Notifiers`.
  - `NotifyConfig`: `windows: bool = True`; `discord_webhook: str = ""` (empty = off; otherwise must start with
    `https://discord.com/api/webhooks/` or `https://discordapp.com/api/webhooks/`); `repeat_after_s: float = 600` (s).
  - `heartbeat.py`: `rss_mb() -> float`; `HeartbeatRecord` (pydantic): `pid, progress_t, alive_t, screen: str, turn:
    int | None, paused: bool, rss_mb: float, note: str`; `Heartbeat(path: Path, clock=time.time, paused: Callable[[],
    bool] = lambda: False, rss: Callable[[], float] = rss_mb)` with `beat(screen: str, turn: int | None, note: str =
    "") -> None` (main loop: sets `progress_t`), `start(every_s: float) -> None` / `stop() -> None` (a background
    thread writes `alive_t`, `paused`, `rss_mb`, never `progress_t`); every write is a temp file + `os.replace`;
    `read_heartbeat(path) -> HeartbeatRecord | None` (None when missing or unreadable).
  - `watchdog.py`: `class Child(Protocol)`: `pid: int`, `poll() -> int | None`, `kill() -> None`.
    `Watchdog(spawn: Callable[[bool], Child], heartbeat: Path, cfg: WatchdogConfig, notifier: Notifier,
    clock=time.time, sleep=time.sleep, log=print)`; `run() -> int`. Every `check_s`: child exited with a code in
    `NO_RESTART` → return it; other exit → restart; after `startup_grace_s`, `now − progress_t > hang_s` and not
    `paused` → kill + restart; `rss_mb > max_rss_mb` → kill + restart. Restart = `spawn(True)` (adds `--resume`) and a
    `warning` notification; more than `max_restarts` within `window_s` → `pause` notification, return `PAUSED`.
  - `WatchdogConfig`: `hang_s: float = 90`, `startup_grace_s: float = 60`, `check_s: float = 5`, `beat_s: float = 5`,
    `max_rss_mb: float = 1500` (prompt §2 RAM ceiling), `max_restarts: int = 3`, `window_s: float = 3600` (all s / MB).
  - CLI: `umabot watch -- <bot command and options>` spawns `[sys.executable, "-m", "umabot.cli", *args,
    "--heartbeat", <watch run dir>/heartbeat.json]`, logs to `<watch run dir>/watchdog.jsonl`, exits with `run()`.
    `umabot notify TEXT` sends one `info` notification through the configured notifiers.

- [ ] **Step 1: Failing tests**

```python
def test_toast_text_only_in_env() -> None:
    calls: list[tuple[list[str], dict[str, str]]] = []
    WindowsToast(run=lambda argv, env: calls.append((argv, env)) or 0).notify("Paused", '<b>"x"</b>', "pause")
    argv, env = calls[0]
    assert "<b>" not in " ".join(argv) and env["UMABOT_TOAST_BODY"] == '<b>"x"</b>'

def test_watchdog_returns_paused_without_restart() -> None:  # child exits 3
    assert wd.run() == ExitCode.PAUSED and spawned == [False]

def test_watchdog_kills_hung_child() -> None:  # progress_t 91 s old, not paused
    wd.run()
    assert children[0].killed and spawned[:2] == [False, True]

def test_watchdog_leaves_an_owner_pause_alone() -> None:  # progress_t old, paused=True
    assert not children[0].killed

def test_watchdog_gives_up_after_three_restarts_in_an_hour() -> None:
    assert wd.run() == ExitCode.PAUSED and len(spawned) == 4 and notes[-1][2] == "pause"
```
  Also: `test_toast_failure_is_logged_not_raised`; `test_discord_posts_json_cut_to_2000`;
  `test_discord_url_must_be_a_webhook` (config `http://example.com/x` → `ConfigError`);
  `test_same_message_not_repeated_within_600s`; `test_one_failing_notifier_does_not_stop_others`;
  `test_heartbeat_write_is_atomic`; `test_background_thread_never_moves_progress`;
  `test_watchdog_restarts_crash_with_resume`; `test_watchdog_kills_on_memory` (1600 MB);
  `test_watchdog_real_child_hang` (real `subprocess.Popen` of `hang_child.py`, which beats twice then sleeps;
  `hang_s=0.5`, `check_s=0.1`, `startup_grace_s=0`: killed within 2 s); `test_watch_command_passes_heartbeat_and_resume`
  (CLI with a fake spawn).
- [ ] **Step 2: Run** `.venv/Scripts/python -B -m pytest tests/supervisor tests/core/test_config.py -q`. Expected:
  FAIL (`ModuleNotFoundError: umabot.supervisor.notify`).
- [ ] **Step 3: Implement.** **Step 4: Check → 0.** **Step 5: Commit** `feat(m3): notifier, heartbeat and watchdog`.

### Task 4: Run DB and per-turn persistence

**Files:**
- Create: `umabot/telemetry/rundb.py`
- Modify: `umabot/core/config.py` (`PathsConfig.run_db: Path = Path("runs/umabot.sqlite")`), `config/umabot.yaml`
- Test: `tests/telemetry/test_rundb.py`

**Interfaces:**
- Consumes: `TurnState` (M2), `Unsure`.
- Produces:
  - `Phase = Literal["seen", "intended", "done"]`; `TurnRecord` (frozen): `career_id: str`, `turn: int` (1..78),
    `phase: Phase`, `action: str | None`, `state_json: str | None`, `screen: str`, `t: float`; `EventRecord` (frozen):
    `run_id, t, kind, data: dict[str, object]`.
  - `RunDb(path: Path, clock=time.time)`: SQLite, WAL mode; tables `careers(career_id PRIMARY KEY, started, ended,
    note)`, `turns(career_id, turn, phase, action, state_json, screen, t)` (append-only), `events(run_id, t, kind,
    data_json)`. Methods: `open_career(note: str = "") -> str` (12 hex digits); `current_career() -> str | None`
    (latest not ended); `end_career(career_id) -> None`; `seen(career_id, turn, state: TurnState | None, screen:
    str) -> TurnRecord`; `intend(career_id, turn, action: str) -> TurnRecord`; `done(career_id, turn, action: str) ->
    TurnRecord`; `last(career_id) -> TurnRecord | None` (highest turn, latest row); `event(run_id, kind, data:
    Mapping[str, object]) -> None`; `events(kind: str | None = None, since_t: float | None = None) ->
    list[EventRecord]`; `close() -> None`.
  - `ResumeKind = Literal["fresh", "continue", "redecide", "next_turn"]`; `reconcile(last: TurnRecord | None,
    screen_turn: int) -> ResumeKind` (pure): no record → `fresh`; same turn, phase seen/done → `continue`; same turn,
    phase intended → `redecide` (never repeat the action blindly); stored + 1 → `next_turn` (the caller marks the
    intent done); anything else → `Unsure("turn", f"screen {screen_turn}, stored {last.turn}")`.

- [ ] **Step 1: Failing tests**

```python
def test_reconcile_mismatch_is_unsure() -> None:  # Review Focus 5
    last = rec(turn=30, phase="seen")
    for screen in (12, 29, 32):
        with pytest.raises(Unsure):
            reconcile(last, screen)

def test_reconcile_same_turn_after_intent_redecides() -> None:
    assert reconcile(rec(turn=30, phase="intended", action="rest"), 30) == "redecide"

def test_reconcile_next_turn() -> None:
    assert reconcile(rec(turn=30, phase="intended", action="rest"), 31) == "next_turn"
```
  Also: `test_records_survive_reopen`; `test_last_is_highest_turn_latest_row`; `test_current_career_ignores_ended`;
  `test_events_round_trip_and_filter_since`; `test_second_connection_reads_while_open` (WAL).
- [ ] **Step 2: Run** `.venv/Scripts/python -B -m pytest tests/telemetry/test_rundb.py -q`. Expected: FAIL
  (`ModuleNotFoundError`).
- [ ] **Step 3: Implement.** **Step 4: Check → 0.** **Step 5: Commit** `feat(m3): run DB with per-turn records`.

### Task 5: Dialog registry

**Files:**
- Create: `umabot/navigation/dialogs.py`, `config/dialogs.yaml`, `tests/fixtures/dialogs/<dialog id>/` (one PNG per
  verified entry, two for `rest_confirm`: the ticked and unticked frames)
- Modify: `assets/templates/` + `templates.toml` (`ok_button`, `race_button`, `start_button`, `go_button`, `checkbox`;
  more only if a button has no template yet), `tests/fixtures/README.md`; dataset labels (`fields.dialog`, not
  committed)
- Test: `tests/navigation/test_dialogs.py`

**Interfaces:**
- Consumes: `Screen`, `ScreenGuess`, `Frame`, `TemplateLibrary`, `TextReader`, `GAME_VIEW`, `carat_visible`, `Actor`.
- Produces:
  - `DialogKind = Literal["carat", "stop", "error", "commit", "info"]`; `DialogAction = Literal["back", "tap", "wait",
    "pause", "restart"]`.
  - `DialogSpec` (frozen pydantic): `id: str`, `kind: DialogKind`, `screens: tuple[Screen, ...]`, `title:
    tuple[str, ...] = ()`, `text: tuple[str, ...] = ()`, `template: str | None = None`, `action: DialogAction`,
    `button: str | None = None` (template tapped by `tap` and by a commit's confirm), `checkbox: Literal["untick"] |
    None = None`, `then: tuple[Screen, ...] = ()`, `verified: bool`.
  - `class RegistryError(ValueError)`; `DialogRegistry.load(path: Path, templates: Collection[str]) ->
    DialogRegistry`: file order = priority; the first entry must be `carat` (kind carat, action pause); `tap` needs a
    `button`; commit entries need a `button`; `verified: false` entries may only `pause` or `restart`. `specs:
    list[DialogSpec]`, `get(id) -> DialogSpec`.
  - `title_band(img) -> tuple[int, int, int, int] | None`: the green title band, found by scanning column x = 555
    inside `GAME_VIEW` for the first run ≥ 30 px of hue 35–85, saturation ≥ 120, value ≥ 150 (OpenCV HSV). On
    `tests/fixtures/screens/dialog/dev-a-2f7ee819c449.png` the band spans y ≈ 322–372; check the thresholds on every
    labelled dialog frame and write the measured ranges next to the constants.
  - `prompt_box(img, lib) -> tuple[int, int, int, int] | None`: the text line just above the dialog's button row (row
    found by `cancel_button`, `close_button` or `ok_button`; offset measured on the race-entry, concert and lesson
    frames).
  - `DialogRegistry.identify(frame: Frame, guess: ScreenGuess, read: TextReader, lib: TemplateLibrary) -> DialogSpec
    | None`: `carat` when the guess is `carat_dialog` or `carat_visible`; then template entries; then, for specs whose
    `screens` include the guess, title-band text vs `title` and prompt text vs `text` (`rapidfuzz.fuzz.ratio` on
    lower case ≥ `MATCH_MIN = 80`); exactly one match → it; none or several → None, logged with the text read.
  - `checkbox_ticked(frame: Frame, lib: TemplateLibrary) -> bool | None`: the `checkbox` template (box outline) inside
    `GAME_VIEW`; ticked when ≥ `TICK_GREEN = 0.05` of its pixels are green (hue 35–85, saturation ≥ 100); None when no
    box is found (fact D1: golden-b `f5af51ef2ada` ticked, `6930fb7db822` unticked).
  - `ensure_unticked(actor: Actor, frame_fn: Callable[[], Frame], lib: TemplateLibrary, label: str, tries: int = 2)
    -> bool`: taps the box centre (input label `label`, by convention `<spec id>:checkbox`) while ticked, re-reading
    a fresh frame after each tap.

First version of `config/dialogs.yaml` (order = priority; `then` lists are checked against the recordings in Task 6):

| id | kind | screens | recognised by | action / button | verified |
|---|---|---|---|---|---|
| carat | carat | carat_dialog, dialog, popup | carat icon or "carat" | pause (Escape first, Task 7) | yes |
| session_error | stop | dialog, popup, unknown | title "Session Error" | pause | no |
| update, data_download | stop | dialog, popup, unknown | titles "Update", "Data Download" | pause (design §7 call 3) | no |
| connection_error, network_error, date_changed, maintenance | error | dialog, popup, unknown | those titles | restart | no |
| rest_confirm, recreation_confirm, infirmary_confirm | commit | dialog | titles "Rest", "Recreation", "Infirmary" | `ok_button`, checkbox untick | yes |
| rest_recreation_confirm | commit | dialog | title "Rest & Recreation" (summer camp) | `ok_button` | yes |
| race_entry | commit | dialog | text "Enter race?" | `race_button` | yes |
| concert_start | commit | dialog | text "Ready to start the concert?" | `start_button` | yes |
| lesson_confirm | commit | dialog | text "Attribute gains over 1,200 will be halved." | the confirm button on those frames | yes |
| skill_confirm | commit | dialog | as read on golden-b `1602c34c5fe2` | its confirm button | yes |
| career_menu | info | popup | title "Menu" (`tests/fixtures/screens/popup/`) | back (never Give Up) | yes |
| bonuses_updated | info | popup | text "Concert bonuses updated!" | `close_button` | yes |
| bonus_effects, skills_learned | info | popup | titles "Bonus Effects", "Skills Learned" | `close_button` | yes |
| race_prediction | info | popup | text "Your trainee seems" | `close_button` | yes |
| race_recommendations | info | unknown, dialog | text "Path to Fame" / "Forge Your Own Path" | back (r-m2-data: Escape closed it unsaved) | yes |
| inspiration_go | info | unknown | template `go_button` (the gold GO!, ≈ 552, 883) | tap `go_button` | yes |

Labelling seed for `fields.dialog` (read from a contact sheet on 2026-11-13; confirm each on a crop sheet):
- dev-a: lesson_confirm `c9006a449de8 ee5b9c3abc43 4aa9a49f7f93 91e674d43a79 b0ccc3b7f63e 2adc5517d6c4`;
  race_entry `2b3d6ff77e81 5e212eefc84e f26c5eeaddc1 b5b8913a449c`; race_recommendations `1da351fef839
  522977e019a9`; rest_confirm `2f7ee819c449 63319d4014cb 3ed036e2a2b4 abf1a876b382`; recreation_confirm
  `39b19a3cf03b cf11c3fbb392`; concert_start `4904f274ba18 e8ce0f90e9cf`; bonuses_updated `cf7920bbe92e`;
  bonus_effects `2f96980b2142`.
- golden-b: lesson_confirm `ca5197fb0567 0e0a8e7e5753 ca60912c2f20 79377ba35dd3 f6268dffaedc 9d08d7a46433
  21fb62109a0c 75957a64f944 249212447a04 f45fe0f6a1a2`; rest_confirm `5141a17b28a9 b91010a8dc18 f5af51ef2ada
  6930fb7db822`; race_entry `e2ccb2121ac4 455a2c0cff8e 425199c3fae5 3b7671a9d889 43220fc27f8e`; inspiration_go
  `29b058928dd8 7122d71991b2 606c0d8d2c58 baba3cfc6e1d 19daa00931f4 9c89c6922852`; skill_confirm `1602c34c5fe2
  9c459dd17086`; skills_learned `0f2ca1b7cd21 154a8e4c2b33`; race_prediction `bd53dd12b214 7cf6acc20522`;
  infirmary_confirm `ba51a8be87d2 141adff7a2f0`; concert_start `adafd1b6a0f8`; bonuses_updated `874d7fe49811
  82a2f04f9e7c`; rest_recreation_confirm `1d670f2a9051`; `1b4b73d519fd` (near-blank) — look before labelling.

- [ ] **Step 1: Label and cut.** `umabot label sheet <session> --screen dialog|popup|unknown`; check every seed frame;
  `umabot label set <id> dialog=<dialog id>`. Copy one frame per verified entry into `tests/fixtures/dialogs/<id>/`
  as `<session>-<frame id>.png`. Cut the new templates from these frames (umabot-dev skill: ≥ threshold on their own
  frames, ≤ 0.78 elsewhere).
- [ ] **Step 2: Failing tests**

```python
@pytest.mark.slow
@pytest.mark.parametrize(("dialog_id", "path"), FIXTURE_DIALOGS)
def test_each_fixture_dialog_identified(dialog_id: str, path: Path) -> None:
    f = frame(path)
    spec = REG.identify(f, classify(f, LIB, RULES), Ocr(), LIB)
    assert spec is not None and spec.id == dialog_id

def test_checkbox_states() -> None:  # fact D1
    assert checkbox_ticked(fx("rest_confirm/golden-b-f5af51ef2ada.png"), LIB) is True
    assert checkbox_ticked(fx("rest_confirm/golden-b-6930fb7db822.png"), LIB) is False

def test_ensure_unticked_gives_up_after_two_taps() -> None:  # the box stays ticked
    assert ensure_unticked(actor(dev), dev.frame, LIB) is False and len(dev.clicks) == 2
```
  Also (fast, with a `FakeOcr`): `test_title_band_on_titled_dialogs` (Rest, Recreation, Infirmary, Skills Learned);
  `test_two_matches_is_none`; `test_unknown_title_is_none`; `test_carat_beats_everything` (carat fixture with OCR
  "Rest" → `carat`); `test_carat_must_be_first`; `test_unverified_entry_cannot_tap`;
  `test_go_button_on_inspiration_frame`; `test_ensure_unticked_taps_box_then_verifies` (frames ticked → unticked: one
  click inside the box, True).
- [ ] **Step 3: Run** `.venv/Scripts/python -B -m pytest tests/navigation/test_dialogs.py -q -m "slow or not slow"`.
  Expected: FAIL (`ModuleNotFoundError: umabot.navigation.dialogs`).
- [ ] **Step 4: Implement. Step 5: Check → 0** (plus the slow run above → PASS).
- [ ] **Step 6: Commit** `feat(m3): dialog registry` (code, YAML, templates, fixtures; not the dataset).

### Task 6: Graph catalogue and recorded-transition coverage

**Files:**
- Create: `config/graph.yaml`, `umabot/navigation/beats.py`
- Modify: `assets/templates/` + `templates.toml` (button templates), `pyproject.toml` (marker `replay`, excluded in
  `addopts` like `golden`), `.claude/skills/umabot-dev/references/screen-map.md` (buttons)
- Test: `tests/navigation/test_graph_catalogue.py`, `tests/navigation/test_beats.py`

**Interfaces:**
- Consumes: `ScreenGraph` (Task 2), `DialogRegistry` (Task 5), `Dataset`, `FrameRecord`.
- Produces: `Beat` (frozen dataclass): `screen: Screen`, `frames: tuple[str, ...]`, `lead_in: tuple[str, ...]`,
  `t0: float`, `t1: float`, `dialog: str | None`, `turn: int | None`, `facility: str | None`.
  `beats_from_session(ds: Dataset, session: str) -> list[Beat]`: verified frames in time order; a run of frames with
  the same (screen, dialog) is one beat; `transition` frames become the next beat's `lead_in`; `turn`, `facility`
  from the beat's last frame's fields. `Gap` (frozen): `src: Screen`, `dst: Screen`, `dialog: str | None`, `frame:
  str`. `graph_gaps(graph, registry, beats) -> list[Gap]`: a consecutive pair (a, b) is explained when
  `graph.between(a.screen, b.screen)` is non-empty, or a's dialog spec lists b's screen in `then`, or a is a commit
  dialog and b's screen is the source of the edge that `opens` it (the recording cancelled it, e.g. golden-b's race
  entry → race list), or b carries a dialog (an interrupt appeared). Pairs where a is `unknown` without a dialog are
  not gaps; they are returned by
  `unknown_runs(beats) -> list[Beat]` and listed in the M3 report.

Starting edge table (complete it until there are no gaps; `T` = template tap):

| id | from | action | to | flags |
|---|---|---|---|---|
| tap_title | title | tap at (555, 700) | loading, home | |
| boot_wait | loading | wait | home, career_turn, paddock, concert_live, title | timeout 120 |
| open_career | home | T `career_button` | continue_career | |
| resume_career | continue_career | T `resume_button` | loading, career_turn | |
| open_training / open_skills / open_races / open_lessons | career_turn | T `training_button` / `skills_button` / `races_button` / `lessons_button` | training_preview / skill_list / race_list / lessons | |
| open_menu | career_turn | T `menu_button` | popup | opens career_menu |
| rest / recreation / rest_recreation / infirmary | career_turn | T `rest_button` / `recreation_button` / `rest_rec_button` / `infirmary_button` | dialog | opens the matching confirm; infirmary: guard infirmary_active |
| race_day | race_day | T `race_day` | race_list | |
| back_training / back_skills / back_lessons / back_races | that screen | T `back_button` (Back where the screen has no button) | career_turn | |
| select_speed … select_wit | training_preview | tap facility | training_preview | change; guard facility_not_selected, arg = facility |
| train | training_preview | tap facility `selected` | event_dialogue, career_turn | commit; guard facility_selected; timeout 30 |
| enter_race | race_list | T `race_button` | dialog | opens race_entry |
| advance_event | event_dialogue | tap at the text box centre (measure, ≈ 555, 880) | event_dialogue, event_choice, career_turn, result | change |
| choose_top | event_choice | T `choice_row`, pick top | event_dialogue, career_turn | commit |
| view_results | paddock | T `view_results` | race_placing, result | timeout 30 |
| tap_placing | race_placing | T `tap_prompt` | result | |
| result_next | result | T `next_button` | result, event_dialogue, career_turn, race_day | change |
| concert_start | concert | T `start_button` | dialog | opens concert_start |
| concert_ff | concert_live | T `concert_ff` | result | timeout 30 |

`needs_policy: [event_choice, concert]`. Dialogs, popups and carat dialogs belong to the registry. Button templates
are cut from full-screen dev frames, away from hint badges (umabot-dev skill, step 4). Reuse templates M2's
classifier fixes already cut (in the working tree on 2026-11-13: `rest_rec_button` for the summer-camp turn screen,
`watch_concert` beside Next on a concert race result, `predictions` on the race list); a race result with
`watch_concert` still leaves by `result_next`, never by Watch Concert.

- [ ] **Step 1: Failing tests**

```python
def test_real_graph_loads() -> None:
    g = ScreenGraph.load(ROOT / "config" / "graph.yaml", LIB.names())
    assert [e.id for e in g.path(Screen.TRAINING_PREVIEW, Screen.SKILL_LIST)] == ["back_training", "open_skills"]

@pytest.mark.parametrize("edge", TEMPLATE_TAPS, ids=lambda e: e.id)
def test_tap_template_found_on_its_screen(edge: Edge) -> None:  # on >= 1 fixture of edge.src
    assert any(LIB.find(img, edge.action.template) for img in fixtures(edge.src))

@pytest.mark.replay
@pytest.mark.parametrize("session", ["dev-a", "golden-b"])
def test_recorded_sessions_have_no_graph_gaps(session: str) -> None:
    assert graph_gaps(GRAPH, REG, beats_from_session(DS, session)) == []
```
  Also: `test_beats_group_runs_and_attach_lead_in` (tmp dataset labelled title, transition, loading, home, home,
  continue_career → beats title, loading (1 lead-in), home (2 frames), continue_career); `test_beats_skip_unverified`;
  `test_beat_carries_turn_and_dialog`.
- [ ] **Step 2: Run** `.venv/Scripts/python -B -m pytest tests/navigation -q -m "replay or not replay"`. Expected:
  FAIL (`ModuleNotFoundError: umabot.navigation.beats`, then gaps listed).
- [ ] **Step 3: Implement `beats.py`, cut templates, write `graph.yaml`.** Add edges until no gap is left; a
  transition the game makes by itself becomes a Wait edge with a comment naming the frame id.
- [ ] **Step 4: Check → 0;** the replay-marked run above → PASS.
- [ ] **Step 5: Commit** `feat(m3): screen graph for every Career screen`.

### Task 7: Navigator

**Files:**
- Create: `umabot/navigation/watch.py`, `umabot/navigation/navigator.py`, `umabot/telemetry/anomaly.py`,
  `tests/navigation/script_device.py` (helper `ScriptDevice`: states → fixture images, `(state, input label) → state`
  moves, optional lead-in frames, inputs it ignores; records `clicks`, `keys`, `labels` (every input label in order)
  and `input_times` (label → clock time); runs on a fake clock)
- Modify: `umabot/perception/recorder.py` (use `watch.thumb`), `umabot/core/config.py`, `config/umabot.yaml`
- Test: `tests/navigation/test_watch.py`, `tests/navigation/test_navigator.py`, `tests/telemetry/test_anomaly.py`

**Interfaces:**
- Consumes: Task 1 (`Actor.back`, `Device.key`), Task 2 (`Edge`, `ScreenGraph`, `GUARDS`), Task 5 (`DialogRegistry`,
  `DialogSpec`, `checkbox_ticked`, `ensure_unticked`), `ScreenGuess`, `Unsure`.
- Produces:
  - `watch.py`: `thumb(img) -> np.ndarray` (64×36 grey, int16); `diff(a, b) -> float` (mean absolute, 0..255);
    `is_black(img, max_mean: float = 8.0) -> bool`; `Stillness(still_diff: float, still_s: float)` with
    `update(f: Frame, screen: Screen) -> bool` (same screen, consecutive diffs ≤ `still_diff`, spanning ≥ `still_s`)
    and `reset()`; `Frozen(after_s: float, max_diff: float)` with `update(f: Frame) -> bool` and `reset()`.
  - `anomaly.py`: `save_anomaly(run_dir: Path, frame: Frame, kind: str, max_files: int = 500) -> Path | None` →
    `<run>/anomalies/<HHMMSS-mmm>-<kind>.png`; None once the cap is reached.
  - `navigator.py`: `Perception` (frozen dataclass): `classify: Callable[[Frame], ScreenGuess]`, `identify:
    Callable[[Frame, ScreenGuess], DialogSpec | None]`, `selected: Callable[[Frame], str]` and `turn:
    Callable[[Frame], int]` (both raise `Unsure`). `Observation` (frozen): `frame`, `guess`, `dialog`, property
    `screen`. `NavErrorKind = Literal["unknown", "timeout", "no_effect", "frozen", "black", "no_path", "no_target",
    "guard", "checkbox", "unregistered_dialog", "error_dialog"]`; `NavError(kind, obs: Observation | None, detail:
    str = "")`; `CaratPause(StopRequested)`; `PauseRequested(Exception)` with `.reason`.
  - `Navigator(device, actor, lib, perception, graph, registry, cfg: NavConfig, run_dir: Path, clock=time.monotonic,
    sleep=time.sleep, on_tick: Callable[[Observation | None], None] = lambda o: None, log=print)`; `opened: str |
    None`; `observe(timeout_s: float | None = None) -> Observation`; `run(edge_id: str) -> Observation`; `go(target:
    Screen) -> Observation`; `confirm(obs: Observation) -> Observation`; `cancel(obs: Observation) -> Observation`;
    `back(label: str) -> Observation | None`.
  - `NavConfig`: `poll_s: 0.1`, `still_s: 0.4`, `still_diff: 1.5` (mean abs on the thumbnail), `min_confidence: 0.3`,
    `unknown_still_s: 5.0`, `stuck_after_s: 30.0`, `frozen_after_s: 20.0`, `frozen_diff: 0.5`, `max_edges_per_go: 12`.
- Behaviour the tests pin:
  1. `observe` returns a still frame that is a known screen with confidence ≥ `min_confidence`, or an identified
     dialog. Unknown and still for `unknown_still_s` → `NavError("unknown")` (frame saved); unknown and changing →
     keep waiting until `timeout_s` (default `stuck_after_s`); black and still → `NavError("black")`; `on_tick` every
     poll.
  2. Interrupts inside every wait, in registry order: carat → `actor.back("cancel carat")`, frame saved, raise
     `CaratPause`; stop → `PauseRequested`; error → `NavError("error_dialog")`; commit with `id != opened` →
     `actor.back(f"cancel {id}")`, keep waiting; info → its action (`tap` button labelled `<id>:<button>`, `back`, or
     wait), keep waiting; a dialog/popup screen nobody identifies → `NavError("unregistered_dialog")` (frame saved).
  3. `run(edge)`: the observed screen must be `edge.src`; guard false or `Unsure` → `NavError("guard")` with no
     input; `Tap(facility="selected")` resolves through `perception.selected` (`Unsure` → `NavError("guard")`);
     template not found → `NavError("no_target")`; one input labelled `edge.id` (`confirm` edges via
     `Actor.confirm`); wait for a still observation in `dst` (for `change` edges, also different from the pre-input
     frame), handling interrupts. At `timeout_s`: still `src` and unchanged since the input → re-send if retries are
     left, else `NavError("no_effect")`; anything else → `NavError("timeout")`. `Frozen` during the wait →
     `NavError("frozen")`. Arriving at a dialog whose id is `edge.opens` sets `opened`.
  4. `go(target)`: plan from the observed screen, run each edge, re-plan when the screen isn't the planned one
     (including a `timeout` whose observation is another known screen); more than `max_edges_per_go` edges or no
     plan → `NavError("no_path")`.
  5. `confirm(obs)`: `obs.dialog.id` must equal `opened`, otherwise it cancels; checkbox `untick` →
     `ensure_unticked` (False → cancel, `NavError("checkbox")`); tap `button` via `Actor.confirm`; wait for `then`;
     `opened = None`. `cancel(obs)`: Escape, wait until the dialog is gone, `opened = None`.
  6. `back(label)`: one Escape, then an observation within `unknown_still_s`, or None.

- [ ] **Step 1: Failing tests** (`ScriptDevice` + a classify lookup per state image, so tests are fast):

```python
def test_no_second_tap_while_screen_changes() -> None:  # Review Focus 1: 3 s of changing frames, then arrival
    nav.run("open_training")
    assert dev.labels == ["open_training"]

def test_select_guard_refuses_selected_facility() -> None:  # Review Focus 2
    with pytest.raises(NavError, match="guard"):
        nav_with(selected=lambda f: "speed").run("select_speed")
    assert dev.clicks == []

def test_commit_dialog_not_opened_by_us_is_cancelled() -> None:  # Review Focus 3
    nav.observe()
    assert dev.keys == [("escape", "cancel rest_confirm")] and not any(l.endswith(":ok_button") for l in dev.labels)

def test_unknown_still_never_clicked() -> None:
    with pytest.raises(NavError, match="unknown"):
        nav.observe()
    assert dev.clicks == [] and dev.keys == [] and clock.now() <= 5.5

def test_carat_dialog_escapes_and_pauses() -> None:
    with pytest.raises(CaratPause):
        nav.observe()
    assert dev.clicks == [] and dev.keys == [("escape", "cancel carat")]
```
  Also: `test_run_edge_arrives`; `test_input_only_on_still_frame`; `test_resend_once_when_nothing_changed`;
  `test_no_effect_after_retries` (two clicks, then `no_effect`); `test_unknown_changing_frames_wait_for_timeout`;
  `test_info_popup_handled_then_jump_back`; `test_confirm_unticks_then_confirms`;
  `test_confirm_refuses_dialog_it_did_not_open`; `test_guard_unsure_refuses`; `test_go_replans_after_unexpected_screen`;
  `test_go_never_takes_commit_edges`; `test_frozen_while_waiting`; `test_black_frame_not_acted_on`;
  `test_on_tick_called_while_waiting`; `test_anomaly_cap` (telemetry); `test_stillness_needs_same_screen_and_time`.
- [ ] **Step 2: Run** `.venv/Scripts/python -B -m pytest tests/navigation tests/telemetry -q`. Expected: FAIL
  (`ModuleNotFoundError: umabot.navigation.navigator`).
- [ ] **Step 3: Implement.** **Step 4: Check → 0.** **Step 5: Commit** `feat(m3): navigator with verify-after-act and
  interrupts`.

### Task 8: Recovery playbooks

**Files:**
- Create: `umabot/supervisor/recovery.py`
- Modify: `umabot/core/config.py`, `config/umabot.yaml`
- Test: `tests/supervisor/test_recovery.py`

**Interfaces:**
- Consumes: Task 7 (`Observation`, `NavError`, `save_anomaly`), Task 1 (`GameLifecycle`, `FakeLifecycle`), Task 3
  (`Notifier`), Task 4 (`RunDb`), `GameUnavailable`.
- Produces:
  - `class RecoveryNav(Protocol)`: `observe(timeout_s: float | None = None) -> Observation`, `go(target: Screen) ->
    Observation`, `back(label: str) -> Observation | None` (the `Navigator` satisfies it).
  - `Rung(StrEnum)`: `BACK, HOME, RESTART, BACKOFF, PAUSE`; `Paused(Exception)` with `reason: str`, `frame: Path |
    None`; `first_rung(err: NavError | GameUnavailable) -> Rung` (pure): unknown, timeout, no_effect, no_target,
    unregistered_dialog, checkbox → BACK; no_path, guard → HOME; frozen, black, error_dialog, `GameUnavailable` →
    RESTART.
  - `Recovery(nav: RecoveryNav, lifecycle: GameLifecycle, reconnect: Callable[[], None], notifier: Notifier, db:
    RunDb, run_id: str, run_dir: Path, cfg: RecoveryConfig, launch_timeout_s: float, clock=time.monotonic,
    sleep=time.sleep, beat: Callable[[], None] = lambda: None, log=print)`; `recover(err: NavError |
    GameUnavailable) -> Observation` (a known observation, or raises `Paused`).
  - A rung succeeds only when the game visibly responded to it: BACK needs the frame to change after the Escape and a
    known still screen after it; HOME needs at least one edge to arrive (already standing on `home` with nothing to
    run is a failure); RESTART needs the boot path to reach `home`. A frozen game therefore climbs to RESTART instead
    of "recovering" on the screen it is stuck on. A recovery that starts within `repeat_window_s` of the previous
    one's end, at the same first rung, starts one rung higher.
  - Rungs: BACK = `nav.back` up to `back_tries`, skipped when the last observation is a known `career_turn` or `home`;
    HOME = `nav.go(cfg.home)`; RESTART = budget check (`restart` events since `now − restart_window_s` ≥
    `max_restarts` → PAUSE), `db.event("restart")`, `lifecycle.close()` (False → PAUSE "game would not close"),
    `launch()`, `wait_window(launch_timeout_s)` (False → BACKOFF), `reconnect()`, `nav.go(cfg.home)` within
    `boot_timeout_s`; BACKOFF = wait `backoff_s[i]` in slices ≤ `beat_every_s` calling `beat()`, then RESTART; after
    the last one → PAUSE; PAUSE = save the frame, `db.event("pause")`, `notify(level="pause")`, raise `Paused`. Each
    rung logs `db.event(run_id, "recovery", {rung, reason, ok, seconds})`. Once per recovery, past
    `escalate_after_s` → `notify(level="warning", "still recovering")`.
  - `RecoveryConfig`: `back_tries: 2`, `home: Screen = career_turn`, `max_restarts: 3`, `restart_window_s: 3600`,
    `backoff_s: (120, 240, 480)`, `escalate_after_s: 180`, `boot_timeout_s: 300`, `beat_every_s: 5`,
    `repeat_window_s: 300` (s).

- [ ] **Step 1: Failing tests**

```python
def test_restart_budget_pauses() -> None:  # Review Focus 4: three restart events in the last hour
    with pytest.raises(Paused, match="restart"):
        rec.recover(GameUnavailable("gone"))
    assert lc.launches == 0 and notes[-1][2] == "pause"

def test_restart_budget_survives_bot_restart() -> None:
    # events written by an earlier Recovery on the same RunDb file count toward the budget
    with pytest.raises(Paused):
        fresh_recovery(same_db).recover(GameUnavailable("gone"))

def test_window_never_appears_backs_off_then_pauses() -> None:  # launch_ok False
    with pytest.raises(Paused):
        rec.recover(GameUnavailable("gone"))
    assert waits == [120, 240, 480] and max(gaps_between_beats) <= 5
```
  Also: `test_first_rung_table` (parametrised); `test_back_rung_recovers_unknown`; `test_back_never_on_known_home`;
  `test_back_counts_only_if_the_screen_changed`; `test_home_without_an_edge_is_not_success` (a frozen game on the
  turn screen after `no_effect` reaches RESTART); `test_repeat_failure_climbs_a_rung`; `test_home_after_back_fails`;
  `test_restart_after_home_fails` (close, launch, reconnect once each; ends on career_turn);
  `test_game_closed_starts_at_restart`; `test_frozen_starts_at_restart`; `test_escalation_notice_after_180s`;
  `test_every_rung_logged`; `test_close_refused_pauses`.
- [ ] **Step 2: Run** `.venv/Scripts/python -B -m pytest tests/supervisor/test_recovery.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** **Step 4: Check → 0.** **Step 5: Commit** `feat(m3): recovery ladder`.

### Task 9: Replay harness and fault injection

**Files:**
- Create: `umabot/device/replay.py`, `umabot/device/faults.py`, `umabot/navigation/oracle.py`
- Test: `tests/device/test_replay.py`, `tests/device/test_faults.py`, `tests/navigation/test_oracle.py`

**Interfaces:**
- Consumes: `Beat` (Task 6), `ScreenGraph` (Task 2), `DialogRegistry` (Task 5), `Perception` (Task 7), `Dataset`,
  `pixel_id`, `TemplateLibrary`, `GameLifecycle` (Task 1).
- Produces:
  - `SimClock(start: float = 0.0)`: `now() -> float`, `sleep(s: float) -> None` (advances).
  - `faults.py`: `FaultKind = Literal["frozen", "unknown", "closed", "popup", "slow", "carat"]`; `Fault` (frozen):
    `kind`, `at_s: float`, `duration_s: float`; `FaultPlan(faults: tuple[Fault, ...] = ())` with
    `draw(seed: int, kinds: Sequence[FaultKind], span_s: float, count: int) -> FaultPlan` (`random.Random(seed)`;
    `at_s` uniform in [10, span_s − 10]; unknown 5–40 s, slow 10–60 s, others until handled).
  - `FrameLabel` (frozen): `screen: Screen`, `dialog: str | None`, `turn: int | None`, `facility: str | None`.
    `FaultImages`: `unknown` (seeded dark noise), `loading` (fixture `screens/loading`), `carat` (fixture
    `screens/carat_dialog`), `popups: list[tuple[np.ndarray, str]]` (fixtures `dialogs/bonus_effects`,
    `dialogs/skills_learned`); `FaultImages.from_fixtures(root: Path, seed: int) -> FaultImages`.
  - `ReplayGame(beats, image: Callable[[str], np.ndarray], labels: Mapping[str, FrameLabel], graph, registry, lib,
    clock: SimClock, faults: FaultPlan = FaultPlan(), fault_images: FaultImages | None = None, boot: Sequence[Beat]
    = (), boot_s: float = 90.0, frame_dt: float = 0.033, tap_tolerance_px: int = 40, seed: int = 0)` implements
    `Device` and `GameLifecycle`; state `pos`, `finished`, `inputs: list[InputLog]` (t, kind, label, ref point, beat,
    frame label, `outcome: Literal["advanced", "step", "ignored", "divergence"]`, `unsafe: bool`), `divergences`,
    `fault_log: list[tuple[Fault, float, float | None]]` (start, cleared); `label_of(img) -> FrameLabel`.
  - Rules: lead-in frames (labelled `transition`) are served evenly over min(recorded gap, 4 s), then the beat's
    frames one per max(0.2, (t1 − t0)/n) s, then the last frame is held. A click advances when its label names an
    edge in `graph.between(cur.screen, nxt.screen)`, or `<cur.dialog>:<button>` of the current beat's dialog spec,
    and its point lies within `tap_tolerance_px` of that target on the current frame; a key advances when that edge is
    Back or the spec's action is back; a Wait edge (or a spec `wait`) advances by itself after the recorded duration,
    capped at 8 s. A `<spec>:checkbox` tap steps to the beat's next frame (the recording's own untick) and is
    otherwise ignored. Escape on a commit-dialog beat advances when the next beat's screen is not in the spec's
    `then` (the recording cancelled it). Any other input on a settled beat is a divergence and changes nothing; inputs during a lead-in
    or a fault frame are ignored; a click on an unknown, transition or carat frame is `unsafe`; Escape is never unsafe.
  - Faults at `at_s`: frozen — the current image repeats (new `t`), every input ignored, until `close()`; unknown —
    the still noise frame for `duration_s`, Escape clears it with probability 0.5 (seeded); closed — `running()`
    False and `frame()` raises `GameUnavailable`; popup — a registry popup frame until its action arrives, then the
    beat continues; slow — the next transition shows `loading` frames for `duration_s`; carat — the carat frame until
    Escape. `close()` → not running; `launch()` → after `boot_s` the boot beats play (the session's opening title →
    loading → home → continue_career → loading), then play resumes at the first `career_turn` beat at or after `pos`
    (call 11); `wait_window(t)` advances the clock and is True once booted.
  - `oracle.py`: `labels_from_dataset(ds, session) -> dict[str, FrameLabel]`; `oracle_perception(game: ReplayGame,
    registry: DialogRegistry) -> Perception` (classify → `ScreenGuess(label.screen, 1.0)`, but `transition` →
    `ScreenGuess(UNKNOWN, 0.0)` as the real classifier gives; identify → `registry.get(label.dialog)` or None;
    selected / turn → the label or `Unsure`); `CachedPerception(inner: Perception, size: int = 512) -> Perception`
    (cache by `pixel_id`, for real-perception replays).

- [ ] **Step 1: Failing tests** (beats built from `tests/fixtures/screens` frames, `graph_small.yaml` and a small
  registry; no datasets):

```python
def test_matching_input_advances() -> None:
    game.click(target("open_training"), "open_training")
    assert game.pos == 1 and game.divergences == []

def test_wrong_input_is_a_divergence_and_changes_nothing() -> None:
    game.click(ref_to_norm(100, 100), "open_training")
    assert game.pos == 0 and len(game.divergences) == 1

def test_closed_game_boots_and_resumes_at_next_turn() -> None:
    game.close(); game.launch(); assert game.wait_window(200)
    play_boot(game)
    assert game.label_of(game.frame().image).screen is Screen.CAREER_TURN and game.pos == NEXT_TURN_BEAT

def test_fault_plan_is_deterministic() -> None:
    assert FaultPlan.draw(7, KINDS, 600, 3) == FaultPlan.draw(7, KINDS, 600, 3) != FaultPlan.draw(8, KINDS, 600, 3)
```
  Also: `test_wait_edge_advances_by_itself`; `test_lead_in_shown_first_and_labelled_transition`;
  `test_frozen_ignores_input_until_closed`; `test_unknown_fault_clears_on_escape_or_after_duration`;
  `test_popup_needs_its_registry_action`; `test_slow_shows_loading_for_duration`;
  `test_carat_fault_clears_only_on_escape`; `test_click_on_transition_is_unsafe`; `test_checkbox_tap_steps_frame`;
  `test_oracle_maps_transition_to_unknown`; `test_labels_from_dataset`; `test_cached_perception_calls_inner_once`.
- [ ] **Step 2: Run** `.venv/Scripts/python -B -m pytest tests/device tests/navigation/test_oracle.py -q`. Expected:
  FAIL (`ModuleNotFoundError: umabot.device.replay`).
- [ ] **Step 3: Implement.** **Step 4: Check → 0.** **Step 5: Commit** `feat(m3): replay harness with fault injection`.

### Task 10: Bot loop and CLI

**Files:**
- Create: `umabot/supervisor/bot.py`, `umabot/supervisor/wiring.py`
- Modify: `umabot/cli/main.py` (`open_session` returns a `DeviceHandle` and a `SteamLifecycle`; commands `run`,
  `nav`, `tour`), `tests/navigation/script_device.py` (lifecycle hooks if needed)
- Test: `tests/supervisor/test_bot.py`, `tests/cli/test_main.py`

**Interfaces:**
- Consumes: Tasks 1, 3, 4, 7, 8; `read_turn`, `read_selected`, `classify`, `Ocr`.
- Produces:
  - Steps: `Go(target: Screen)`, `Do(edge_id: str)`, `Confirm()`, `Cancel()`, `Hold(seconds: float)`, `Done()`;
    `Step` = their union; `class Policy(Protocol): def next(self, obs: Observation, ctx: BotContext) -> Step`;
    `BotContext` (frozen): `career_id: str`, `turn: int | None`, `resume: ResumeKind | None`, `opened: str | None`.
  - `HoldPolicy(poll_s: float = 2.0)`: go to career_turn, then hold (M4 replaces it). `TourPolicy(stops:
    tuple[Screen, ...] = (TRAINING_PREVIEW, SKILL_LIST, RACE_LIST, LESSONS), dialogs: tuple[str, ...] = ("rest",
    "recreation"), rounds: int = 1)`: go to each stop and back; for each dialog edge `Do` it, read the checkbox (untick
    when ticked, logged), then `Cancel`; never a commit; `Done` after `rounds` (0 = until stopped).
  - `Bot(nav, recovery, perception, db: RunDb, heartbeat: Heartbeat, notifier: Notifier, policy, lifecycle:
    GameLifecycle, run_id: str, run_dir: Path, clock=time.monotonic, sleep=time.sleep, log=print, fault: LiveFault |
    None = None)`; `run(resume: bool) -> ExitCode`. Loop: career = `db.current_career()` when resuming, else (or when
    none) `db.open_career()`; each tick `nav.observe()` (`NavError`/`GameUnavailable` → `recovery.recover`); on
    `career_turn` read the turn (`Unsure` 3 times → pause "turn unreadable"); the first turn after a start or a
    recovery restart goes through `reconcile` (`Unsure` → pause "turn mismatch"; `next_turn` → `db.done` for the
    intent); `db.seen` once per turn; a `Do` of a commit edge, or of an edge opening a commit dialog, writes
    `db.intend` before the input; `heartbeat.beat` from `nav.on_tick`. Exits: `Done` → OK; `Paused`, `CaratPause`,
    `PauseRequested` → PAUSED (`Paused` was already notified by `Recovery`; the other two notify here, level
    `pause`); `OwnerActivity` → OWNER; `StopRequested` → STOPPED.
  - `LiveFault(kind: Literal["closed", "hang"], at_s: float, every_s: float | None = None)` from `--fault
    closed@40` or `closed@1800/1800`: closed → `lifecycle.close()` at those times (needs `--live`); hang → the main
    loop stops (the heartbeat thread keeps `alive_t`, not `progress_t`).
  - `wiring.py`: `real_perception(cfg: UmabotConfig, lib, registry, ocr) -> Perception` (classify with `screens.yaml`,
    `registry.identify` with RapidOCR, `read_selected(...)[0]`, `read_turn(...).turn`); `build_bot(cfg, session,
    policy, run: RunContext, resume: bool, fault: LiveFault | None) -> Bot`.
  - CLI: `umabot run [--live] [--resume] [--heartbeat PATH] [--fault KIND@S[/R]]`; `umabot nav SCREEN [--live]`;
    `umabot tour [--live] [--rounds N] [--fault ...] [--heartbeat PATH]`; exit code = `ExitCode`; `--live` with
    `dry_run: true` → `LIVE_REFUSED`. With `--live` and no game window, the command launches the game through
    `SteamLifecycle` and waits up to `launch_timeout_s` before opening the session (a watchdog restart after a game
    crash must not die on `GameNotFound`). `Session` gains `lifecycle: GameLifecycle` and `paused: Callable[[],
    bool]` (the F8 state, fed to `Heartbeat`).

- [ ] **Step 1: Failing tests**

```python
def test_turn_mismatch_pauses() -> None:  # Review Focus 5
    db.seen(career, 30, None, "career_turn")
    assert bot(turn=lambda f: 33).run(resume=True) == ExitCode.PAUSED and notes[-1][2] == "pause"

def test_resume_after_intent_cancels_commit_dialog() -> None:  # Review Focus 3
    db.intend(career, 8, "rest")  # the screen shows rest_confirm
    bot().run(resume=True)
    assert ("escape", "cancel rest_confirm") in dev.keys and not any(l.endswith(":ok_button") for l in dev.labels)

def test_intent_written_before_commit_input() -> None:
    rows = db_rows(career, 8)  # policy: Do("rest"), Confirm()
    assert [r.phase for r in rows] == ["seen", "intended"] and rows[1].t < dev.input_times["rest_confirm:ok_button"]
```
  Also: `test_hold_policy_persists_turn_once_per_turn`; `test_resume_continues_same_career`;
  `test_next_turn_marks_intent_done`; `test_carat_exits_paused`; `test_owner_activity_exits_owner`;
  `test_stop_key_exits_stopped`; `test_tour_visits_each_stop_and_never_commits`;
  `test_tour_unticks_a_ticked_box_then_cancels`; `test_heartbeat_progress_each_tick`;
  `test_live_fault_closed_calls_lifecycle_at_its_times`; CLI `test_run_refuses_live_when_dry_run`,
  `test_fault_closed_needs_live`, `test_nav_goes_to_screen` (fake session), `test_live_run_launches_missing_game`.
- [ ] **Step 2: Run** `.venv/Scripts/python -B -m pytest tests/supervisor/test_bot.py tests/cli -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** **Step 4: Check → 0.** **Step 5: Commit** `feat(m3): bot loop, run/nav/tour commands`.

### Task 11: Replay runner and the fault-injection gate

**Files:**
- Create: `umabot/supervisor/replay_run.py`, `tests/replay/__init__.py`, `tests/replay/test_sessions.py`
- Modify: `umabot/cli/main.py` (`replay` command)
- Test: `tests/supervisor/test_replay_run.py`, `tests/cli/test_main.py`

**Interfaces:**
- Consumes: Tasks 6, 7, 8, 9, 10.
- Produces:
  - `FollowScript(game: ReplayGame, graph: ScreenGraph)` (a `Policy`): the next beat's screen → `Do` of the first
    non-commit edge in `graph.between(cur, nxt)`, else the first commit edge; a dialog it opened → `Confirm()` when
    the next beat's screen is in the spec's `then`, else `Cancel()`; a Wait transition → `Hold(0.5)`; `game.finished`
    → `Done()`; no edge → raises `ScriptGap` (Task 6 should have caught it).
  - `ReplayResult` (pydantic): `session`, `seed`, `perception: Literal["oracle", "real"]`, `faults: list[Fault]`,
    `finished: bool`, `exit_code: int`, `pause_reason: str | None`, `recoveries: dict[str, int]` (by rung),
    `restarts: int`, `divergences: int`, `unsafe_inputs: int`, `detect_s: list[float]`, `recover_s: list[float]`,
    `warned: list[float]` (warning notification times), `turns_seen: int`, `turn_beats: int`, `sim_s: float`.
  - `run_replay(ds: Dataset, session: str, *, seed: int, kinds: Sequence[FaultKind], count: int, slice_beats: int |
    None, perception: Literal["oracle", "real"], cfg: UmabotConfig, tmp: Path) -> ReplayResult` — SimClock for
    everything; `ReplayGame` (boot beats from the session's opening, or dev-a's when it has none); oracle or
    `CachedPerception(real_perception(...))`; `Navigator`, `Recovery` (reconnect no-op, capturing notifier, `RunDb` in
    `tmp`), `Bot` with `FollowScript`; a slice = `slice_beats` beats from a seeded `career_turn` beat. Decoded frames
    are cached with a ceiling of 1 GB RAM.
  - `gate(r: ReplayResult) -> list[str]` (empty = pass):
    1. `unsafe_inputs == 0`;
    2. oracle runs: `divergences == 0`;
    3. `finished`, or `exit_code == PAUSED` with `pause_reason == "carat"` when a carat fault was injected;
    4. each fault detected (first recovery input or pause) ≤ 30 s after it starts, and back on a scripted beat ≤ 180 s
       after it starts or a warning sent by then;
    5. no recovery outside an active fault, and none for `slow` faults (a clean run has `recoveries == {}`);
    6. `restarts ≤ 3` per simulated hour;
    7. `turns_seen == turn_beats` (every career_turn beat recorded once) and no turn-mismatch pause.
  - CLI: `umabot replay SESSION [--faults K,K,...] [--seed N] [--runs R] [--slice BEATS] [--real]` prints one line per
    run and the gate verdict, writes `replay.json` to the run folder, exits 0 only when every run passes.
  - `tests/replay/test_sessions.py` (marker `replay`; skips without `datasets/`): oracle — dev-a and golden-b whole
    and clean; each of the six kinds × seeds 1–5 on 40-beat slices; mixed (all six kinds, 3 faults per slice) × seeds
    1–5. Real perception (markers `replay` and `slow`): dev-a × {clean, mixed} × seeds 1–2, gate items 1 and 6
    required; the rest reported.

- [ ] **Step 1: Failing tests** on the fixture beats of Task 9:

```python
def test_clean_fixture_script_passes_gate(tmp_path: Path) -> None:
    r = run_fixture_replay(tmp_path, kinds=(), count=0)
    assert r.finished and gate(r) == [] and r.recoveries == {}

@pytest.mark.parametrize("kind", ["frozen", "unknown", "closed", "popup", "slow"])
def test_each_fault_survived(tmp_path: Path, kind: str) -> None:
    r = run_fixture_replay(tmp_path, kinds=(kind,), count=1, seed=3)
    assert gate(r) == [] and r.unsafe_inputs == 0

def test_carat_fault_pauses(tmp_path: Path) -> None:
    r = run_fixture_replay(tmp_path, kinds=("carat",), count=1, seed=3)
    assert r.exit_code == ExitCode.PAUSED and r.pause_reason == "carat" and gate(r) == []

def test_gate_flags_an_unsafe_input() -> None:
    assert "unsafe" in " ".join(gate(result(unsafe_inputs=1)))
```
  Also: `test_gate_flags_a_spurious_recovery`; `test_gate_flags_slow_detection` (detect 31 s);
  `test_replay_command_writes_report` (CLI on a tmp dataset built from fixtures; exit 0, `replay.json` written).
- [ ] **Step 2: Run** `.venv/Scripts/python -B -m pytest tests/supervisor/test_replay_run.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** **Step 4: Check → 0.**
- [ ] **Step 5: Run the gate** `.venv/Scripts/python -B -m pytest -m replay tests/replay -q` and
  `.venv/Scripts/umabot replay dev-a --faults frozen,unknown,closed,popup,slow,carat --runs 5 --slice 40`. Expected:
  all PASS; the CLI ends with `gate: PASS (5/5)`. A failure is reproduced with its printed seed, fixed in the owning
  module with a regression test there (`debug-stuck-run` skill §3–4), never by loosening the gate.
- [ ] **Step 6: Run** `.venv/Scripts/python -B -m pytest -m "replay and slow" tests/replay -q` (real perception) and
  record the numbers for the report. Expected: 0 unsafe inputs.
- [ ] **Step 7: Commit** `feat(m3): replay runner and fault-injection gate`.

### Task 12: Live verification and M3 report

**Files:**
- Create: `docs/milestones/r-m3-live.md`, `docs/milestones/r-m3-report.md`, `docs/incidents.md` (if absent)
- Modify: `docs/PROGRESS.md`, `docs/adr/0008-navigation.md` (status accepted, result),
  `.claude/skills/umabot-dev/SKILL.md` (navigation and recovery section; M3 commands),
  `.claude/skills/umabot-dev/references/screen-map.md`; `config/dialogs.yaml`, `config/graph.yaml`, templates and
  fixtures when the live runs meet something new (Task 5/6 procedure, with tests)

Setup **[LIVE]**: game full-screen 1920×1080 on the owner's Grand Concert career at a turn screen; computer use granted
`umamusumeprettyderby.exe`; `safety.dry_run: false` for this session only. Bot commands run in the background; Claude
watches `log.jsonl` and screenshots, presses keys only (F9 stops the bot). Carat rule from Global Constraints.

- [ ] **Step 1 [LIVE]:** `umabot record dev-m3 --split dev --minutes 150` in the background for the whole session.
- [ ] **Step 2 [LIVE]:** `umabot nav career_turn --live`, then `umabot tour --live --rounds 2`. Pass: exit 0, no
  recovery events, turn unchanged in the run DB, every edge arrived in the log; the checkbox state read on each Rest
  and Recreation open matches the screenshot.
- [ ] **Step 3 [LIVE] Game crash:** `umabot tour --live --rounds 2 --fault closed@40`. Pass: the game closes and comes
  back via Steam (title → home → continue_career → career_turn), the tour finishes, one `restart` event, recovery
  ≤ 180 s by the log, reconcile says `continue`. Record what Resume shows mid-career (settles call 11; change the
  harness rule if it differs). A boot popup that pauses the bot gets registered, then this step re-runs.
- [ ] **Step 4 [LIVE] Watchdog:** `umabot watch -- tour --live --rounds 2 --fault hang@30`. Pass: the bot is killed
  ~90 s after the hang, restarted with `--resume`, the tour completes, `watchdog.jsonl` shows one restart, exit 0.
- [ ] **Step 5 [LIVE] Per-turn persistence:** `umabot run --live` for 60 s (turn N `seen`), F9; `umabot run --live
  --resume` for 60 s. Pass: log `resume continue turn N`, no new career row.
- [ ] **Step 6 [LIVE] Notification:** `umabot notify "Umabot M3 test"`. Pass: the toast shows in a screenshot. Discord
  stays off.
- [ ] **Step 7 [LIVE] Soak, 2 h:** `umabot watch -- tour --live --rounds 0 --fault closed@1800/1800`. Pass: ≥ 3 game
  restarts all recovered ≤ 180 s, no unexplained pause, no watchdog restart, RAM ≤ 1,500 MB in every heartbeat, turn
  unchanged, daily cap not hit.
- [ ] **Step 8:** set `safety.dry_run: true` again; `git diff config/umabot.yaml` shows no change.
- [ ] **Step 9: Gate** (`milestone-gate` skill): check → 0; `pytest -m replay -q` PASS; `pytest -m golden -q` PASS
  (M2 must pass before M3 is done); `/code-review` on the M3 diff and `/security-review` on the input, lifecycle and
  notification code (CLAUDE.md table), findings fixed or deferred in the report.
- [ ] **Step 10: Write** `r-m3-live.md` (each live step: command, run id, result, timings) and `r-m3-report.md`
  (shipped; metrics vs targets: detection ≤ 30 s, recovery ≤ 180 s, replay pass rates per fault kind, restarts, live
  results, RAM; gaps: unverified registry entries, `unknown_runs`, real-perception completion, 48 h soak in M7; next
  step M4). Tick M3 in `PROGRESS.md`, accept ADR 0008, update the skill and screen map, log live bugs in
  `docs/incidents.md`. Commit `docs(m3): navigation and recovery report`.

## Self-review

Spec coverage (design row M3, prompt §7 and §16, the brief):

| Requirement | Task |
|---|---|
| Screen graph: nodes = `Screen`, edges with expected destinations and timeouts; path-finding | 2, 6 |
| Interrupts and dialog registry (carat → cancel + pause, Rest/Infirmary confirm with the checkbox, Race Recommendations, Bonuses Updated, Inspiration GO!, goal/concert results) | 5, 7 (results are graph edges in 6) |
| Playbooks: back/close → home → restart via `steam://rungameid/3224770` → backoff → pause + notify | 1, 3, 8 |
| Watchdog process (hang, memory) | 3, 12 |
| Per-turn persistence, resume mid-career | 4, 10, 12 |
| Replay harness from `datasets/` with frozen frame, unknown screen, game closed, popup, slow transition | 9, 11 |
| Survives fault injection; detect ≤ 30 s; recover ≤ 3 min or escalate | 11 (gate), 12 (live) |
| Unknown or failed check → stop and save the frame; never guess; never carats | 7, 8 |
| Escape = back; Skip in events; fall-through taps; last facility selected | 1, 6, 7 |
| Live steps run by Claude with `dry_run: false` and `--live` | 12 |

Checked: every name in a Consumes block is produced by an earlier task (`Perception` and `Observation` in 7,
`Beat` in 6, `ExitCode` in 3, `ResumeKind` in 4, `DialogSpec` in 5); the heartbeat record is `HeartbeatRecord` so it
can't clash with `Beat`. The Skip Off toggle is deliberately out (call 19). Each Review Focus line has its test in its
owning task. Fixed during review: a frozen game could have "recovered" through BACK/HOME on the screen it froze on
(now a rung needs a visible response, and repeats climb a rung); recorded cancels of commit dialogs were neither a
graph edge nor a harness input (now both rules exist); `ensure_unticked` needed a label; a watchdog restart after a
game crash needed the CLI to launch the game.
