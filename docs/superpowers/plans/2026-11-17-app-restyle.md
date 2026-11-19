# Umabot app restyle ("Real" look, live Dashboard) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Restyle the Umabot desktop app to look and feel like the owner's "Real" app. The Home → Overview page
becomes a live Dashboard of the career being played, and Settings gains Real-depth customisation.

**Architecture:** The same pywebview window and plain HTML/CSS/JS (`umabot/app/web/`).
- **The look** is rebuilt on CSS design tokens with Real's components.
- **New Python modules** feed the JS through `window.pywebview.api`:
  - `live.py`: a read-only run-DB snapshot for the Dashboard.
  - `roster.py`: the trainee cards.
  - `pictures.py`: GameTora art cached on disk.
  - `botcfg.py`: the app-owned bot configs.
- **The bot is untouched.** It still runs as the LoopBridge child.

**Tech Stack:** Python 3.12, pywebview (WebView2), plain HTML/CSS/JS (no framework, no build), SQLite read-only,
pytest.

**Spec:** [`docs/superpowers/specs/2026-11-17-app-restyle-design.md`](../specs/2026-11-17-app-restyle-design.md) (owner-approved 2026-11-17).

**References:**
- The look: `docs/research/real-app-style.md`.
- The approved mockups: `.superpowers/brainstorm/370589-1794976941/content/overview-layouts.html` (choice
  "dashboard") and `customization.html`.

## Global Constraints

- **The app sends no input to the game.**
  - No change to how the bot plays or decides.
  - Start = a shadow run, Go Live = `umabot loop`, Stop as today.
  - The carat rule is shown locked on.
- **The run DB is opened read-only.** Use `sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)`, one
  connection per call, closed after. Polling is at most once a second; each query is bounded (latest turn row, last
  ≤ 50 decisions/events).
- **Configs.** `config/umabot.yaml` is never written. The app writes only `config/app_settings.json`,
  `config/app_dry.yaml` and `config/app_live.yaml`. `app_live.yaml` exists only while Safety allows live play.
- **Settings stay backward compatible.** AppSettings gains fields with defaults, so old settings files load. The old
  theme names (Midnight, Graphite, Navy, Forest) stay valid.
- **No external scripts, stylesheets or web fonts.** Remove the Google Fonts link. System fonts only (Segoe UI,
  Bahnschrift, Consolas, Georgia, Trebuchet MS, Verdana). The only network use is GameTora picture downloads in
  `pictures.py`, sending only a card/character id.
- **Motion.** Animations use transform/opacity. Animations, blur, glass and the rainbow border can each be turned
  off, and `prefers-reduced-motion` is honoured.
- **Shadow careers** (`careers.note = 'shadow'`) are left out of Careers, Roster counts and the "last career" card.
- **Tests and checks.** TDD for every Python function. JS/CSS are verified visually in the built-in browser through
  `mockApi()` (Task 9), and in the real window at the end. The existing `tests/app` suite (72 tests) keeps passing.
  ruff and mypy pass.
- **Commits.** End every commit with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Push after every
  commit with `git push github restart:refs/heads/new-umabot/restart`.

## Review Focus

1. **The run DB is busy or locked while the bot writes** (WAL). `live_snapshot` must never raise into the UI. A
   failed read returns the last good snapshot with `stale=True`. Test in Task 2.
2. **No career at all** (a fresh install, an empty DB) and **a career with no turn rows yet** (setup screens, a
   shadow run). The Overview must show the idle card or "Watching" from memory, not crash or show NaN. Tests in
   Task 2.
3. **A trainee picture that fails to download** (offline, 404, a non-image) leaves the initials tile, is not
   retried more than once per app session, and never blocks the UI thread. Tests in Task 4.
4. **A settings file from the old app** (no new fields, an unknown theme name) loads with defaults and doesn't
   reset the user's existing choices. Tests in Task 1.
5. **Changing a Bot setting while the bot runs** rewrites the config file, and the bot picks it up from the next
   career. It never touches `safety.dry_run` in `app_dry.yaml` (always true). Tests in Task 5.

---

### Task 1: Settings model for the new customisation

**Files:**
- Modify: `umabot/app/settings_store.py` (AppSettings, SettingsStore validation)
- Test: `tests/app/test_settings_store.py`

**Interfaces:**
- Produces new `AppSettings` fields, with defaults:
  - Theme and look: `theme="Midnight"` (adds Turf, Dirt, Sakura, Trophy Blue, Gold Ship, Grand Live, Light;
    "Custom" also allowed), `custom_colors: dict[str,str] = {}` (keys `bg, surface, surface2, border, text, muted,
    accent, glow, danger, warning, success`, `#rrggbb`), `grid=False`, `colorful_icons=False`,
    `font="Segoe UI"`.
  - Window: `radius=8` (0–20), `border=1` (0–4), `rainbow_border=False`, `opacity=100` (40–100),
    `solid_when_focused=True`.
  - Background extras: `watermark=False`, `pause_unfocused=False`. The background itself also accepts `"trainee"`
    and `"track"`.
  - Motion and sound: `animations=True`, `anim_speed=1.0` (0.5–2.0), `anim_style="smooth"` (smooth / snappy /
    minimal), `button_sound="none"` (none / click / soft), `fanfare=True`.
  - Title bar: `show_version=False`, `nav_arrows=True`, `mac_buttons=False`.
  - Window behaviour: `always_on_top=False`, `start_with_windows=False`.
  - Notifications: `toast=True`.
  - `bot: dict = {}`, the bot overrides Task 5 consumes.
- Validation: an out-of-range or wrong-type value falls back to that field's default, field by field (the rest of
  the file is kept); an unknown theme becomes "Midnight".

- [ ] **Step 1:** Write failing tests in `tests/app/test_settings_store.py`:
  - `test_old_file_loads_with_new_defaults`: a dict with only today's fields loads, keeps them, and has
    `radius == 8` and `anim_style == "smooth"`.
  - `test_bad_values_fall_back_one_by_one`: `{"radius": 99, "opacity": "x", "theme": "Nope", "accent": "#123456"}`
    gives radius 8, opacity 100, theme Midnight and keeps the accent.
  - `test_custom_colors_keep_only_valid_hex`: `{"bg": "#000000", "text": "red", "zzz": "#ffffff"}` gives
    `{"bg": "#000000"}`.
  - `test_new_theme_names_are_accepted`, parametrized over the eight new names.
- [ ] **Step 2:** Run them; they fail.
  `.venv\Scripts\python -m pytest tests/app/test_settings_store.py -q`
- [ ] **Step 3:** Implement the fields and per-field validation in `settings_store.py`.
- [ ] **Step 4:** Run `tests/app -q`; all pass.
- [ ] **Step 5:** Commit: `feat(app): settings for the Real-style customisation`.

### Task 2: Live snapshot for the Dashboard

**Files:**
- Create: `umabot/app/live.py`
- Modify: `umabot/app/api.py` (`AppApi.live()`), `umabot/app/history.py` (leave shadow careers out)
- Test: `tests/app/test_live.py`, `tests/app/test_history.py`

**Interfaces:**
- Produces `live_snapshot(db_path: Path, last: dict | None = None) -> dict`, with these keys:
  - `career_id`: `str | None`, the newest open non-shadow career, else the newest open shadow career.
  - `mode`: `"playing" | "watching" | "idle"`. playing = an open run career with a turn row. watching = an open
    shadow career. idle = neither.
  - `turn`: `int | None`; `date_text`, `goal_text`: str; `goal_turns_left`: `int | None`.
  - `energy`, `mood` (1–5), `stats`, `caps`, `skill_pts`. From the latest `turns.state_json` row; for a shadow
    career, from the memory's `last_state`.
  - `songs`: `songs_learned` from the latest memory row.
  - `trainee`: the card name, from memory.
  - `last_decision`: `{"turn", "chosen", "why"}` | None. `why` is built from `inputs_json`: the chosen facility's
    gains, failure %, rainbow count, and the margin over the runner-up when the decision has candidates.
  - `activity`: up to 20 newest items, each `{"t", "icon", "title", "detail"}`. They come from decisions (train,
    race, rest, recreation, lessons, skills, events) and `events` rows (pause, exit), mapped to plain words
    ("Trained Speed", "Raced Satsuki Sho", "Learned Dance Step Advanced", "Bought Focus, Straightaway Adept",
    "Paused: …").
  - `problems`: up to 10 newest `pause` events, each `{"t", "reason", "frame"}`.
  - `last_career`: `{"trainee", "rank", "rating", "ended"}` | None, the newest ended non-shadow career with a final
    result (memory `final`).
  - `minutes_left`: `int | None`, the median seconds between consecutive turn rows this career × (78 − turn) / 60.
  - `rating_estimate`: `{"value": int, "rank": str}` | None. `RatingTables.load()`: the sum of `sst(stat)` + the
    unique bonus by stars (as `umabot/sim/career.py` scores it) + the grade of `skills_bought` from the catalogue.
    Labelled an estimate in the UI.
  - `stale`: bool.
- On any `sqlite3.Error`, it returns `{**(last or empty_snapshot()), "stale": True}`. `empty_snapshot()` has
  `mode="idle"` and every other value None or empty.
- Produces `AppApi.live() -> dict`, which keeps the last snapshot between calls (`self._live`).
- `history()` skips careers whose note is `"shadow"`.

- [ ] **Step 1:** Write failing tests in `tests/app/test_live.py`, using a temporary run DB built with
  `umabot.telemetry.rundb.RunDb` (open a career, `db.seen(...)` turn rows, `db.decide(...)` or the existing writer,
  memory rows through `MemoryStore`):
  - `test_empty_db_is_idle`
  - `test_open_run_career_with_turns_is_playing`: checks turn, stats, songs, trainee and `last_decision.chosen`.
  - `test_shadow_career_without_turns_is_watching_from_memory`
  - `test_activity_words_for_train_race_lessons_skills`: one decision of each kind gives the four titles above.
  - `test_pause_event_is_a_problem_and_an_activity_line`
  - `test_last_career_skips_shadow_and_unfinished`
  - `test_locked_db_returns_last_snapshot_marked_stale`: a path to a directory, not a DB, plus `last`, gives
    `last` values with `stale is True`. This is Review Focus 1.
  - `test_minutes_left_from_turn_spacing`
  - In `tests/app/test_history.py`: `test_history_leaves_out_shadow_careers`.
- [ ] **Step 2:** Run them; they fail.
- [ ] **Step 3:** Implement `live.py`, the `AppApi.live()` wrapper and the history filter. Read the writer names
  in `umabot/telemetry/rundb.py` and `umabot/policy/memory.py` to build the fixtures, and match the
  JSON keys you read to what they write.
- [ ] **Step 4:** Run `tests/app -q`; all pass. Run against the real DB once with
  `python -c "from umabot.app.live import live_snapshot; print(live_snapshot(Path('runs/umabot.sqlite')))"`. Expect
  `mode` idle and `last_career` = Maruzensky S 15,830.
- [ ] **Step 5:** Commit: `feat(app): live run-DB snapshot for the Dashboard`.

### Task 3: Roster data

**Files:**
- Create: `umabot/app/roster.py`
- Modify: `umabot/app/api.py` (`AppApi.roster()`)
- Test: `tests/app/test_roster.py`

**Interfaces:**
- Produces `roster(db_path: Path, owned: Path = ROOT/"data/owned_trainees.json", plans: Path = ROOT/"data/trainee_plans.json") -> list[dict]`.
  - Each item: `{"card", "card_id", "chara_id", "name", "outfit", "distance", "style", "surface", "best_rank",
    "best_rating", "careers"}`.
  - `chara_id = card_id // 100`.
  - The counts and best results are from non-shadow finished careers.
  - Sorted by careers, then best rating, both descending.
- `AppApi.roster()` returns it, with names hidden when `hide_names` is on.

- [ ] **Step 1:** Write failing tests:
  - `test_roster_lists_owned_trainees_with_plan_fields`: tiny owned/plans files in `tmp_path`.
  - `test_roster_counts_finished_non_shadow_careers_and_best_rank`
  - `test_chara_id_is_card_id_floor_100`
- [ ] **Step 2:** Run them; they fail. Then implement, run them and see them pass. Check the real file shapes with
  `python -c` on the real `data/owned_trainees.json` and `trainee_plans.json`.
- [ ] **Step 3:** Commit: `feat(app): roster data for the trainee cards`.

### Task 4: Trainee pictures, cached

**Files:**
- Create: `umabot/app/pictures.py`
- Modify: `umabot/app/api.py` (`AppApi.picture(card_id: int) -> str | None`)
- Test: `tests/app/test_pictures.py`

**Interfaces:**
- Produces `PictureCache(directory: Path, fetch: Callable[[str], bytes] = _urlopen_bytes)` with:
  - `url_for(card_id: int) -> str | None`: the local served path (`user/pictures/{card_id}.png`) when cached, else
    None. A missing picture starts a background download.
  - `ensure(card_id: int) -> bool`: download synchronously (used by the thread and the tests).
- Sources, tried in order:
  - `https://gametora.com/images/umamusume/characters/thumb/chara_stand_{card_id}.png`
  - `https://gametora.com/images/umamusume/characters/icons/chr_icon_{card_id // 100}.png`
- Only a PNG/JPEG whose header checks out and is under 2 MB is saved. One failed attempt per card per session
  (`self._failed`).
- `directory` = `assets.user_web_dir() / "pictures"`, so the page can load it relative to `user/`.
- The User-Agent is a generic `"Umabot/0.2"`: no user details.

- [ ] **Step 1:** Write failing tests with a fake `fetch`:
  - `test_cached_picture_has_a_url_without_fetching`
  - `test_first_source_404_falls_back_to_icon`
  - `test_non_image_bytes_are_not_saved`
  - `test_a_failed_card_is_not_retried_this_session`: Review Focus 3.
  - `test_url_for_never_blocks`: a fetch that sleeps 2 s; `url_for` returns None in under 0.1 s.
- [ ] **Step 2:** Run them; they fail. Then implement, run them and see them pass.
- [ ] **Step 3:** Commit: `feat(app): trainee pictures from GameTora, cached on disk`.

### Task 5: Bot settings as app-owned configs

**Files:**
- Create: `umabot/app/botcfg.py`
- Modify: `umabot/app/loop_bridge.py` (Start uses `app_dry.yaml`), `umabot/app/api.py` (`bot_settings()`,
  `save_bot_settings(changes)`, rewrite configs on save and on Safety changes), `umabot/app/window.py` (paths)
- Test: `tests/app/test_botcfg.py`, `tests/app/test_loop_bridge.py`, `tests/app/test_api.py`

**Interfaces:**
- `BOT_KEYS: dict[str, tuple[str, type, object]]`: dotted config key → (label, type, the value "on" means):
  - `career.packet_facilities`, `career.skip_empty_lessons`
  - `career.skill_visit_points` (int, 600 / 1000)
  - `nav.reuse_obs_s` (float, 0 / 1.5), `nav.still_s` (float, 0.4 / 0.3)
  - `career.guest_legacy`, `packets.enabled`, `packets.read_state`
  - `career.buy_skills`, `career.use_alarm_clocks`
- `write_bot_config(src: Path, out: Path, overrides: Mapping[str, object], live: bool) -> Path`.
  - It reads `src` (`config/umabot.yaml`) and applies only known keys from `overrides`.
  - It always sets `safety.dry_run = not live`, and `input.backend = "plugin"` when live.
  - It writes `out` with a header comment. `src` is never written.
- `LoopBridge(..., dry=Path)`: Start runs `--config app_dry.yaml`. `live_config()` is replaced by
  `write_bot_config(..., live=True)`.
- `AppApi.bot_settings() -> dict` returns `{key: {"label", "value", "on"}}`, the current value being the override,
  else `umabot.yaml`'s.
- `save_bot_settings(changes)` stores them in `AppSettings.bot`, rewrites `app_dry.yaml` (always) and
  `app_live.yaml` (only if it exists), and returns `{"ok", "applies": "now" | "next career"}`: next career when the
  bridge is running.

- [ ] **Step 1:** Write failing tests:
  - `test_dry_config_always_has_dry_run_true_even_if_overridden`: an override of `safety.dry_run: false` is ignored.
    This is Review Focus 5.
  - `test_unknown_keys_are_ignored`
  - `test_live_config_sets_plugin_backend_and_dry_run_false`
  - `test_source_config_is_never_written`: compares the bytes before and after.
  - `test_start_uses_the_dry_config`: in `test_loop_bridge.py`, the argv has `--config …app_dry.yaml`.
  - `test_saving_while_running_says_next_career`: in `test_api.py`, with the fake bridge.
- [ ] **Step 2:** Run them; they fail. Then implement and run `tests/app -q`; all pass, including the existing
  bridge tests.
- [ ] **Step 3:** Commit: `feat(app): Bot settings write app-owned dry and live configs`.

### Task 6: Window behaviour from Python

**Files:**
- Modify: `umabot/app/window.py` (DesktopApi)
- Test: `tests/app/test_window_layout.py`

**Interfaces:**
- `DesktopApi.set_opacity(percent: int) -> None`: Win32 `SetLayeredWindowAttributes` on the pywebview hwnd. The
  percent is clamped to 40–100.
- `DesktopApi.set_on_top(on: bool) -> None`
- `DesktopApi.set_start_with_windows(on: bool) -> dict`. It writes or deletes the value `Umabot` under
  `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`, set to the same command as `create_shortcut`, only when
  the user toggles it, and returns `{"ok", "error"}`.
- Pure helpers, so they can be tested: `opacity_alpha(percent) -> int` (0–255) and `run_key_command(python: str,
  root: Path) -> str`.

- [ ] **Step 1:** Write failing tests: `test_opacity_alpha_clamps_and_scales` (40 → 102, 100 → 255, 10 → 102,
  150 → 255) and `test_run_key_command_quotes_paths_with_spaces`.
- [ ] **Step 2:** Run them; they fail. Then implement, run them and see them pass. The Win32 calls themselves are
  checked by hand in Task 10.
- [ ] **Step 3:** Commit: `feat(app): window opacity, always on top, start with Windows`.

### Task 7: The look: tokens, frame and components

**Files:**
- Modify: `umabot/app/web/index.html`, `umabot/app/web/app.css` (rewrite), `umabot/app/web/app.js` (theme,
  frame, navigation)
- Test: `tests/app/test_web_assets.py` (update the ids it checks; add `test_no_external_fonts_or_scripts`)

**Interfaces (JS, all in `app.js`):**
- `PALETTES`: name → `{bg, surface, surface2, border, text, muted, accent, glow, danger, warning, success}` for
  Midnight, Graphite, Navy, Forest, Turf, Dirt, Sakura, Trophy Blue, Gold Ship, Grand Live and Light. The colours
  come from the customization mockup's strips. `applyTheme()` writes them as CSS variables `--bg … --success`, plus
  `--radius`, `--border-w`, `--font`, `--anim` (anim_speed) and the classes `anim-snappy|anim-minimal|no-anim`,
  `grid-on`, `rainbow`, `colorful-icons`, `mac-buttons`.
- `SECTIONS`: `[{id: "home"|"run"|"careers"|"roster"|"settings", icon, title, subtitle}]`.
  - `renderSwitcher()` draws the "Umabot ▾" dropdown: an icon, a bold title, the grey subtitle, ✓ on the current
    one.
  - `history: string[]` drives the ‹ › arrows.
- `STATUS`: playing (green, pulsing dot), watching (blue), paused (amber), idle (grey), stopped (red).
  `renderStatus(snapshot, bridgeRunning, lastEvents)` puts "Playing · turn 42" in the title bar.
- Component builders that return elements:
  - `card()`, `chip(text, tone)`, `toggle(value, onChange)`, `slider(min, max, step, value, fmt, onChange)`,
    `segmented(options, value, onChange)`, `dropdown(options, value, onChange)`, `keyChip(text)`,
    `settingsRow({icon, title, sub, control})`, `group(rows)`, `sectionHeader(text)`.
  - `emptyState(icon, text)` and `modal({icon, title, sub, body})` (a blurred backdrop).
  - `pictureCard({img, initials, chipsTL, chipsTR, badges, category, title})`: `img` null gives the initials tile.
- The look follows `docs/research/real-app-style.md` exactly (radii, pills, uppercase grey section headers, the
  white selected segment, green toggles).

- [ ] **Step 1:** Update `tests/app/test_web_assets.py`: the ids the new HTML must have (`switcher`, `status`,
  `navBack`, `navFwd`, `sideSearch`, `screen-home`, `screen-run`, `screen-careers`, `screen-roster`,
  `screen-settings`, `dash`, `panelTabs`) and `test_no_external_fonts_or_scripts` (no `http` in `<link>`/`<script
  src>`). Run them; they fail.
- [ ] **Step 2:** Rewrite `index.html`/`app.css` and the frame, theme and navigation parts of `app.js` with the
  builders above. Keep every existing API call and the hotkey, notice and dialog wiring.
- [ ] **Step 3:** Run `tests/app -q`; all pass.
- [ ] **Step 4:** Commit: `feat(app): Real-style frame, tokens and components`.

### Task 8: Pages

**Files:**
- Modify: `umabot/app/web/app.js`, `umabot/app/web/index.html`

**What each page shows.** These are the spec's goals 2–5, in Task 7's components.
- **Home → Overview (the Dashboard).**
  - It polls `api.live()` every 1 s while the page is visible, and `poll_events()` as today.
  - **Now-playing card:** the picture (`api.picture(card_id)`, which falls back to the initials tile), the card
    name, "scenario · distance · style", chips (● Live / ● Watching, the date, "Goal: … in N turns"), the turn
    progress bar with "Turn N of 78 · about M min left", and on the right "Rating so far ≈ RANK" plus
    "last career RANK RATING".
  - **Stats:** bars of value/cap, coloured per stat (Speed #60a5fa, Stamina #f472b6, Power #fb923c, Guts #f87171,
    Wit #4ade80).
  - **Tiles:** Energy %, Mood word, Skill points, Songs n/18.
  - **Last decision:** one line plus the grey reason.
  - **Bottom panel:** tabs Activity (the `activity` list with icons), Log (the console lines, moved here from Run)
    and Problems (`problems`, each with an "Open frame" link through an existing or new `api.open_path`). A status
    dot sits at the right.
  - **Idle:** the last-career card with its result, plus Start and Go Live (Go Live only when Safety allows).
  - **Stale:** a grey "reconnecting…" chip.
- **Home → Update log:** the changelog in Real's "What's New" style (a LATEST chip, dates).
- **Run:** Start/Stop/Go Live/Go Dry and the full log, so the Dashboard isn't duplicated.
- **Careers:** the existing trend chart, then a grid of career picture cards (rank chip, rating, songs, date,
  trainee), from `api.history()`, with the trainee filter. Empty: `emptyState("No careers yet")`.
- **Roster:** a grid of `pictureCard`s from `api.roster()`: the distance and style chips, a best-rank badge and the
  careers count. View-only.
- **Settings:** sidebar search (filters rows by title and subtitle), with these sections:
  - **Appearance:** exactly the customization mockup's rows. Advanced → Colours edits `custom_colors` with
    `<input type=color>`, and Reset all restores the defaults.
  - **Window:** opacity, solid when focused, always on top, keep over side panel, start with Windows, app icon and
    shortcut (moved from Appearance).
  - **Bot:** the `api.bot_settings()` rows as toggles (the two-value keys are toggles that flip between the "off"
    and "on" values, e.g. skill visit points 600/1000). An "applies from the next career" banner shows while
    running.
  - **Safety:** today's controls, plus the locked "Never spends carats" row.
  - **Hotkeys:** key chips for pause and stop and the emergency-stop text, all display-only.
  - **Notifications:** Windows toast, sound when the bot stops, career-end fanfare, Discord webhook (display: "set
    in config").
  - **Data:** open runs folder, clear picture cache, reset all settings.
- **Sounds:** the button click and the career-end fanfare are generated with WebAudio. No files.

- [ ] **Step 1:** Extend `mockApi()` with `live`, `roster`, `picture`, `bot_settings` and `save_bot_settings`.
  Three live states (playing at turn 42 with the mockup's numbers, watching, idle) switch every 10 s in preview,
  so every Dashboard state can be seen.
- [ ] **Step 2:** Build the pages. Keep JS functions per page (`renderOverview`, `renderCareers`, `renderRoster`,
  `renderSettings(section)`).
- [ ] **Step 3:** Run `tests/app -q`; all pass.
- [ ] **Step 4:** Commit: `feat(app): Dashboard, Careers, Roster and Real-style Settings pages`.

### Task 9: Visual check in the built-in browser

- [ ] **Step 1:** Serve `umabot/app/web/` with a static server through `.claude/launch.json`
  (`python -m http.server 8765 --directory umabot/app/web`), then `preview_start`. Index.html runs on `mockApi()`.
- [ ] **Step 2:** For each section, and the three Dashboard states, read the page and take a screenshot.
  - Compare them against the approved mockups and `real-app-style.md`.
  - Check that the console has no errors (`read_console_messages onlyErrors`).
  - Check light and dark themes, a 900 px wide window and reduced motion.
- [ ] **Step 3:** Fix what's off. Commit: `fix(app): visual pass`.

### Task 10: The real window, and the wrap-up

- [ ] **Step 1:** Launch `python -m umabot app` and check it with computer use (python.exe is granted).
  - The Dashboard shows idle with the last career.
  - The pictures load, or show initials.
  - Opacity, always on top and the rainbow border work.
  - Start → "Watching" appears → Stop. This is a shadow run only. **No Go Live** without the owner's OK.
- [ ] **Step 2:** Add a `CHANGELOG.md` entry for v0.2.0 (what changed, in plain words) and bump the version the
  app shows.
- [ ] **Step 3:** Run the full `tests/app`, ruff and mypy. Commit: `docs(app): v0.2.0 changelog`. Push.
- [ ] **Step 4:** Final review: one fresh reviewer on the whole range (executing-plans' final review), with the
  Review Focus above.
