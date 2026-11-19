# Desktop App Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A pywebview desktop app (Home, Live run, Settings) in the approved Real-style concept that starts/stops the dry-run bot, streams its output, and saves the owner's themes, backgrounds and icon.

**Architecture:** `umabot/app/` holds pure-Python pieces (settings store, profiles, assets, bot bridge, `AppApi`) that are unit-tested without a window, plus a vanilla HTML/CSS/JS front end in `umabot/app/web/`. `python -m umabot app` opens a pywebview window whose `js_api` is `AppApi`; JS polls `poll_events()` every 250 ms.

**Tech Stack:** Python 3.12, pywebview 6 (WebView2), Pillow, pywin32 (already installed), vanilla JS/CSS (Inter + JetBrains Mono from Google Fonts).

**Spec:** [`docs/superpowers/specs/2026-11-12-app-design.md`](../specs/2026-11-12-app-design.md) (+ concept `.dc.html` files under the session scratchpad `umabot-app/project/`, copied into `docs/app-concept/` in Task 5 for reference).

## Global Constraints

- The app never sends game input; only the bot's `Actor`/`Mouse` path clicks, and only when **both** `dry_run = false` in `config/settings.toml` **and** the session's Go live is on. Every launch starts in dry run.
- Switching to dry run takes effect before the bot's next click.
- No network port is opened. Only Google Fonts is loaded remotely.
- Backgrounds/icons are copied into `%LOCALAPPDATA%\Umabot\` (`backgrounds\`, `icons\`); allowed background types: `.png .jpg .jpeg .webp .gif .mp4 .webm`; icons: `.png .jpg .jpeg .ico`.
- Defaults (from the concept): theme `Midnight`, accent `#4ade80`, background `none`, dim 45, blur 2, glass true, density `comfortable`, hide_names false, sound_on_stop true, keep_over_side_panel false, icon `None`.
- Hide names masks trainee/trainer names on every screen and in the console, and replaces screenshot paths with "screenshot saved".

## Review Focus

- **A background file that isn't an image/video (or a huge file)** → refused with a message, settings unchanged (Task 2 `test_rejects_wrong_type`, `test_rejects_huge_file`).
- **settings.toml with comments when the Safety switch flips dry_run** → only the `dry_run` line changes, comments survive (Task 3 `test_set_dry_run_keeps_comments`).
- **Go live while `dry_run = true`** → refused, stays dry (Task 3 `test_go_live_refused_when_settings_dry`).
- **Switching to dry run mid-run** → the next click goes to the dry mouse (Task 3 `test_switch_to_dry_mid_run`).
- **Corrupt or hand-edited `app_settings.json`** → bad values clamped/dropped, the app still opens (Task 1 `test_corrupt_file_gives_defaults`, `test_values_clamped`).

---

### Task 1: Settings store and profiles

**Files:** Create `umabot/app/__init__.py`, `umabot/app/settings_store.py`, `umabot/app/profiles.py`, `config/profiles/maruzensky-mile.toml`. Test `tests/app/test_settings_store.py`, `tests/app/test_profiles.py`.

**Interfaces — Produces:**
- `AppSettings` dataclass with the Global defaults plus `active_profile: str = "maruzensky-mile"`, `window: dict | None = None` (x, y, w, h); `to_dict()`, `from_dict(d) -> AppSettings` (drops unknown keys, clamps dim 0–85, blur 0–20, theme ∈ {Midnight, Graphite, Navy, Forest}, accent `#rrggbb`, background ∈ {none, picture, gif}, density ∈ {comfortable, compact}).
- `SettingsStore(path: Path)`: `load() -> AppSettings` (missing/corrupt → defaults), `save(s: AppSettings) -> None` (atomic write), `update(changes: dict) -> AppSettings`.
- `Profile` dataclass (`key, name, trainee_card_id, trainee_name, scenario, distance, style, surface, stat_targets: dict`); `load_profiles(dir: Path) -> dict[str, Profile]`; `get_profile(dir, key) -> Profile | None`.

- [ ] **Step 1: Failing tests:** `test_defaults`, `test_round_trip`, `test_values_clamped` (dim 200 → 85, blur -3 → 0, theme "Pink" → "Midnight", accent "red" → "#4ade80"), `test_unknown_keys_dropped`, `test_corrupt_file_gives_defaults`; `test_loads_maruzensky_profile` (card id 100402, "Our Grand Concert", Mile, Front, Turf), `test_missing_profile_is_none`.
- [ ] **Step 2:** Run `.venv\Scripts\python -m pytest tests/app -q`. Expected: FAIL (imports).
- [ ] **Step 3:** Implement. Profile TOML keys: `name`, `scenario`, `distance`, `style`, `surface`, `[trainee] card_id, name`, optional `[stat_targets]`.
- [ ] **Step 4:** Run again. Expected: PASS. **Step 5:** Commit `feat(app): settings store and build profiles`.

### Task 2: Assets — backgrounds, icon, shortcut

**Files:** Create `umabot/app/assets.py`. Test `tests/app/test_assets.py`. Add `pywebview>=6`, `pillow>=11` to `requirements.txt` and install.

**Interfaces — Produces:**
- `data_dir() -> Path` (`%LOCALAPPDATA%\Umabot`, overridable by env `UMABOT_DATA_DIR` for tests).
- `import_background(src: Path, kind: str) -> Path` — `kind` "picture" (`.png .jpg .jpeg .webp`) or "gif" (`.gif .webp .mp4 .webm`); max 200 MB; copies to `data_dir()/backgrounds/<sha1-12>.<ext>`; raises `AssetError` otherwise.
- `import_icon(src: Path) -> Path` — `.png .jpg .jpeg .ico`; writes `data_dir()/icons/app.ico` with sizes 16/24/32/48/64/128/256 (Pillow); raises `AssetError`.
- `default_icon_path() -> Path` — `umabot/app/web/icon.ico`, generated once from the horseshoe-and-leaf SVG drawn with Pillow (no external art).
- `create_shortcut(target_cmd: str, args: str, icon: Path, name="Umabot") -> Path` — Desktop `.lnk` via `win32com.client.Dispatch("WScript.Shell")`.
- `apply_window_icon(hwnd: int, icon: Path) -> None` — `WM_SETICON` small + big.

- [ ] **Step 1: Failing tests:** `test_import_picture_copies_into_data_dir` (tmp `UMABOT_DATA_DIR`), `test_rejects_wrong_type` (`.exe` → `AssetError`), `test_rejects_huge_file` (monkeypatched size limit), `test_gif_kind_accepts_mp4`, `test_import_icon_writes_multisize_ico` (Pillow reopens it, sizes include 256), `test_default_icon_exists_after_call`.
- [ ] **Step 2–4:** FAIL → implement → PASS (shortcut and WM_SETICON get `@pytest.mark.live` tests only).
- [ ] **Step 5:** Commit `feat(app): background and icon assets`.

### Task 3: Bot bridge, live gate, dry-run switch

**Files:** Create `umabot/app/bot_bridge.py`, `umabot/app/settings_toml.py`. Modify `umabot/platform/input.py` (add `SwitchableMouse`). Test `tests/app/test_bot_bridge.py`, `tests/app/test_settings_toml.py`, extend `tests/platform/test_input_capture_hotkeys.py`.

**Interfaces — Produces:**
- `SwitchableMouse(live_mouse, dry_mouse)` with `click(ref_pt, label)` routing to live only while `.live` is True; `set_live(bool)`.
- `read_dry_run(path) -> bool`; `set_dry_run(path, value: bool) -> None` (rewrites only the `dry_run =` line, keeps comments; adds the line if missing).
- `Event(kind: str, text: str, t: float)`; kinds `log`, `screen`, `stopped`, `error`.
- `BotBridge(make_runner: Callable[[Callable[[str], None], Controls], Runner], settings_toml: Path, hide_names: Callable[[], bool])`:
  `start() -> bool` (False if running), `stop()`, `running -> bool`, `go_live() -> tuple[bool, str]` (refused while settings dry_run is true or not running live-capable), `go_dry()`, `poll(max_n=200) -> list[Event]`. The runner's log lines become events; a line matching `^\d\d:\d\d:\d\d (\w+)$` becomes kind `screen`; `saved ... frame: <path>` text is masked when hide_names() is True.

- [ ] **Step 1: Failing tests:** `test_switchable_routes_by_flag`; `test_set_dry_run_keeps_comments`; `test_set_dry_run_adds_missing_line`; `test_start_stop_runs_runner_on_thread` (fake runner that logs 3 lines then waits for stop); `test_events_in_order`; `test_screen_lines_become_screen_events`; `test_go_live_refused_when_settings_dry`; `test_switch_to_dry_mid_run` (SwitchableMouse live → go_dry → next click lands in dry mouse); `test_hide_names_masks_paths`.
- [ ] **Step 2–4:** FAIL → implement → PASS. The real `make_runner` (used in Task 6) builds `Runner(Capturer, TemplateLibrary, Ocr, SwitchableMouse(make_mouse(... live=True ...) or DryRunMouse, DryRunMouse()), controls, settings, log=...)`.
- [ ] **Step 5:** Commit `feat(app): bot bridge with session-only live switch`.

### Task 4: AppApi (the JavaScript bridge)

**Files:** Create `umabot/app/api.py`, `CHANGELOG.md`. Test `tests/app/test_api.py`.

**Interfaces — Produces:** `AppApi(store, profiles_dir, bridge, find_window=GameWindow.find, dialogs=PywebviewDialogs(), version="0.1.0")` with methods returning JSON-safe dicts:
`get_state()` → `{settings, profile|null, game: {found, width, height, fullscreen}, safety: {dry_run_setting, live_session}, running, version, changelog: [{version, date, items}]}`;
`poll_events()` → list of `{kind, text, t}`; `start_run()`, `stop_run()`; `save_settings(changes)` → settings; `choose_background(kind)` → `{ok, url|error}` (url = `/user/backgrounds/<file>` served by pywebview's http server from data_dir; see Task 6); `choose_icon()`, `reset_icon()`; `go_live()` → `{ok, message}`; `go_dry()`; `set_dry_run_permission(allow_live: bool)` → safety; `create_shortcut()` → `{ok, path|error}`.
`fullscreen` = client width/height equal the monitor size. Hide names applies to `profile.trainee_name` in `get_state`.

- [ ] **Step 1: Failing tests** with fakes (fake window finder, fake dialogs returning a tmp file or None, fake bridge): `test_state_reports_game_and_profile`, `test_state_masks_names_when_hidden`, `test_save_settings_validates`, `test_choose_background_cancel_returns_not_ok`, `test_choose_background_sets_settings`, `test_go_live_passes_bridge_message`, `test_changelog_parsed` (CHANGELOG `## 0.1.0 — 2026-11-12` + bullets).
- [ ] **Step 2–4:** FAIL → implement → PASS. **Step 5:** Commit `feat(app): JavaScript API`.

### Task 5: Front end

**Files:** Create `umabot/app/web/index.html`, `app.css`, `app.js`; copy the three concept files to `docs/app-concept/`. Test `tests/app/test_web_assets.py`.

Build the three screens of the concept as `<section data-screen="home|run|settings">` plus a shared "Coming soon" section for History/Roster; theme via CSS variables on `:root` set by JS from settings (`--bg --side --panel --line --pill --well --accent --pad`); background layer `<div id="bg">` holding `<img>` or `<video autoplay muted loop playsinline>` + `#dim`; glass = semi-transparent panel colours + `backdrop-filter: blur(12px)`; narrow layout `@media (max-width: 1000px)` collapses the sidebar to icons and stacks cards; console renders events (screen lines muted, stops amber, errors red); Settings controls call `pywebview.api.*` and re-render; Go live opens a confirm dialog (`<dialog>`); every button a real `<button>`, inputs labelled, contrast ≥ 4.5:1.

- [ ] **Step 1: Failing test:** `test_index_parses_and_ids_exist` — parse `index.html` with `html.parser`, collect ids; every `getElementById('x')`/`$('#x')` id in `app.js` exists; `app.css` defines all variables `app.js` sets.
- [ ] **Step 2–4:** FAIL → write files → PASS. **Step 5:** Commit `feat(app): front end in the approved concept style`.

### Task 6: Window, CLI command, live check

**Files:** Create `umabot/app/window.py`; modify `umabot/__main__.py` (`app` command). Test `tests/app/test_window_layout.py`.

**Interfaces — Produces:** `side_panel_rect(game_client: Rect, screen: tuple[int,int]) -> Rect` (left = game x of ref 1000, full client height, width to the client's right edge); `run_app()` — pywebview window (title "Umabot", 1200×760 or saved geometry, `min_size=(880, 600)`, `background_color="#0b0b0c"`, frameless with the header as drag region via `pywebview-drag-region` class), `js_api=AppApi(...)`, http_server enabled with `data_dir()` exposed under `/user/`, window icon applied after `shown`, geometry saved on close, `on_top` while running when keep_over_side_panel; sound on stop via `winsound.MessageBeep`.

- [ ] **Step 1: Failing tests:** `test_side_panel_rect_fullscreen` (client 0,0,1920,1080 → Rect(1000,0,920,1080)); `test_side_panel_rect_windowed` (client 250,137,1291,726 → left 250+672, width 1291−672).
- [ ] **Step 2–4:** FAIL → implement → PASS; full suite green.
- [ ] **Step 5 (live):** `python -m umabot app`: check Home shows the game as found/full-screen and the Maruzensky profile; switch theme, accent, background (a test PNG and GIF made with Pillow in the scratchpad), dim/blur/glass, density, hide names; Start a dry run and see screen lines stream; F9 and Stop end it; Go live is refused while `dry_run = true`; custom icon applies; shortcut created. Record in `docs/milestones/app-verification.md`.
- [ ] **Step 6:** Commit `feat(app): desktop window and \`umabot app\` command`.
