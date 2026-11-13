# Umabot desktop app — design

Date: 2026-11-12
Status: **approved by the owner 2026-11-12** ("i approve of it, go ahead with building")
Visual reference: the owner-approved Claude Design concept "Umabot App Concept"
(https://claude.ai/artifact/WGQTtj4w3de7Hsz7kTjXUU, screens Home, Live run, Settings › Appearance), inspired by the look
of the "Real" app (dark, minimal, sidebar + icon tabs, monospace values, bottom notice bar).

## 1. Intent

A desktop app to start, watch and control Umabot instead of the command line, with the owner's customisation:
themes, accent colours, picture/GIF backgrounds (dim, blur, see-through "glass" panels) and a custom app icon. The owner
said: build it now from the latest concept; it gets updated once the bot can play.

## 2. Goals (v1)

- **Window and look** exactly as the concept: title bar with logo and centred icon tabs (Home, Live run, History,
  Roster, Settings), collapsible sidebar, light notice bar at the bottom, Inter + JetBrains Mono.
- **Home:** live game status (window found, client size, full-screen or not), trainee/scenario/build from the active
  profile, bot version, safety status (dry run / live, carat guard), What's new (from `CHANGELOG.md`), Start / Stop.
- **Live run:** start and stop the existing dry-run watcher (`Runner`) from the app; stream its output (screen seen each
  second, stops and why, saved screenshot paths) into the console; pause/stop also from F8/F9. The Stats and Decision
  cards show "Appears when the bot plays (milestone 2)" until the bot publishes that data.
- **Settings › Appearance**, all working and saved: theme preset (Midnight, Graphite, Navy, Forest), accent (6 swatches
  + custom picker), background None / Picture / GIF (file chooser; PNG, JPG, WebP, GIF, MP4/WebM loop), dim 0–85 %,
  blur 0–20 px, glass panels, density, hide names, sound when the bot stops, keep the window over the game's side panel,
  app icon (any PNG/JPG/ICO, converted to .ico; used for the window, taskbar and a desktop shortcut).
- **Settings › Safety:** dry run on by default; switching to live asks to confirm; shows the carat rule (read-only).
- `python -m umabot app` opens it; a "Create desktop shortcut" button makes a shortcut with the chosen icon.

## 3. Non-goals (v1)

History, Roster, phone view, run queue, notifications to other devices, bot-behaviour settings: their tabs exist and
show "Coming soon". No packaging into an .exe yet.

## 4. Anti-goals

- The app never sends game input itself; only the bot's `Actor` clicks, and only with `--live` + `dry_run = false`.
- It never opens a port other devices can reach. (Amended during the build: pywebview serves the page from its own
  server bound to `127.0.0.1`, reachable from this PC only; the owner's backgrounds and icon preview are copied into
  that served folder, `umabot/app/web/user/`, because a served page can't load `file://` files.)
- It never covers the game area the bot clicks while live (x 150–960 of the game's 1920×1080 frame): "keep over the side
  panel" places it at x ≥ 1000; the bot's own covered-point check stays as the backstop.
- Background files are copied into the app's own data folder; the app never loads remote content except Google Fonts.

## 5. Approaches

| Approach | Trade-off | Decision |
|---|---|---|
| **pywebview** (native window, WebView2) + HTML/CSS/JS front end, Python `js_api` bridge | Concept's HTML/CSS carries over; GIF/video and glass blur are native; same page can serve a phone later; adds pywebview + pythonnet | **Chosen** (Claude's call; owner handed over the how) |
| PySide6 / Qt widgets | Native, but the look must be rebuilt in QSS; animated backgrounds and blur are clumsy | Rejected |
| Electron / Tauri | Separate JS runtime and build chain for a Python bot | Rejected |

## 6. Design

- `umabot/app/` package:
  - `server.py` — `AppApi` class exposed to JavaScript through pywebview `js_api`: `get_state()`, `poll_events()`,
    `start_run()`, `stop_run()`, `save_settings(dict)`, `choose_background(kind)`, `choose_icon()`,
    `reset_icon()`, `set_live(bool)`, `create_shortcut()`.
  - `settings_store.py` — `AppSettings` dataclass, JSON file `config/app_settings.json`, validated (unknown keys
    dropped, values clamped), defaults = the concept's defaults (Midnight, mint `#4ade80`, background None).
  - `bot_bridge.py` — runs `Runner` on a background thread; its `log` goes into a thread-safe queue; JS polls
    `poll_events()` every 250 ms (no `evaluate_js` from the bot thread). Stop = set the Controls stop flag.
  - `assets.py` — copies a chosen background/icon into `%LOCALAPPDATA%\Umabot\` (`backgrounds\`, `icons\`),
    converts the icon to multi-size `.ico` with Pillow, applies it to the window (`WM_SETICON`) and to the shortcut.
  - `web/` — `index.html`, `app.css`, `app.js` (vanilla JS, no build step; three screens as sections; theme applied with
    CSS variables; backgrounds as `<img>`/`<video>` layer + dim layer + `backdrop-filter` glass).
- Window: 1200×760 default, resizable, remembers size and position; dark title area drawn by the app (frameless with
  custom min/max/close buttons, like the concept) — fallback to the normal Windows frame if frameless dragging misbehaves.
- New dependencies: `pywebview`, `Pillow` (pythonnet comes with pywebview on Windows).

## 7. Testing

- Unit tests: settings validation/round-trip, `AppApi` methods with a fake runner and fake file dialog, icon conversion,
  background copy (rejects non-image files, keeps the extension), event queue ordering.
- The front end gets a small JS-free check: `index.html` parses and every id `app.js` uses exists.
- Live check: open the app on the owner's PC, switch theme/accent/background, start and stop a dry run, confirm the log
  streams and F8/F9 work, and confirm the game still reads as full-screen.

## 8. Calls made after the builder check (Claude's calls; the owner may overrule)

1. **Going live.** Both of the bot's gates stay. `dry_run = false` in `config/settings.toml` is the owner's
   standing permission; the app's **Go live** switch stands in for the `--live` flag, for **this session only** (every
   launch starts in dry run). Go live confirms first and is refused while `dry_run = true`, with a button on
   Settings › Safety that sets `dry_run` (confirmed, rewritten keeping the file's comments). **Switch to dry run** takes
   effect immediately, mid-run: the bridge swaps in a `DryRunMouse` before the next click (the safe direction is never
   delayed).
2. **Keep over the side panel.** The game runs borderless full-screen (`Fullscreen mode` 1), so clicking the app does
   not minimise it. With the switch on, the app lines up with the game window's real client rect: left edge at the
   game's reference x 1000 mapped to screen pixels, full height, width to the right edge (920 px at 1920×1080),
   always-on-top while a run is going. A narrow layout is needed anyway: below 1000 px wide the sidebar collapses to
   icons and the two Live-run cards stack. Starting a run still focuses the game; the on-top app stays visible. The bot
   never needs to click the side panel (it has the game view's buttons), and its covered-point check is the backstop.
3. **Profiles.** The app introduces the simple build-profile format milestone 2 needs anyway:
   `config/profiles/<name>.toml` with `name`, `trainee` (card id + display name), `scenario`, `distance`, `style`,
   `surface`, optional `stat_targets`; `active_profile` in `config/app_settings.json`. First profile:
   `maruzensky-mile.toml` (Maruzensky [Hot☆Summer Night], Grand Concert, Mile / Front Runner / Turf). No profile →
   Home shows "No profile yet".
4. **Density and hide names.** Density = Comfortable / Compact (spacing scale), a small switch on Appearance.
   Hide names masks trainee and trainer names on every screen **and** in the console, and replaces screenshot paths
   with "screenshot saved", so it is safe for streaming or screen sharing.

## 9. Left to the builder

Exact CSS, icon sizes in the .ico, polling interval tuning, file-dialog filters, how the sidebar collapses.
