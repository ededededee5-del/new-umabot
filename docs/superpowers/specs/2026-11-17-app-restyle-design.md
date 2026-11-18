# Umabot desktop app: restyle in the style of "Real", with a live Dashboard (design)

Date: 2026-11-17. Approved direction from the owner: approach A (restyle the existing app), Overview layout A
"Dashboard", the customisation page as mocked (`.superpowers/brainstorm/370589-1794976941/content/customization.html`,
"exactly how I envisioned it").

## Intent

The owner likes the app's current frame but finds it "really bland and not interesting". They want it to look and
feel like "Real", a Windows app on their PC that Claude surveyed page by page
(`docs/research/real-app-style.md`). When the bot plays and they glance at the app, they look at the **Overview**,
which becomes a live dashboard of the career.

The owner's wider priority is a finished bot plus a working app, with features added later. This restyle is the
app part of that.

## Goals

1. **Real's frame.**
   - The "Umabot ▾" section switcher with subtitles, and back/forward arrows.
   - A status dot in the title bar: green Playing · turn N, grey Idle, amber Paused, red Stopped.
   - A per-section sidebar with a search box (Settings) and icons.
   - Real's cards, chips, segmented controls, toggles, sliders, dropdowns, key chips, modals over blur, and empty
     states (a big faded icon plus one line).
2. **Home → Overview = Dashboard (layout A).**
   - **The "now playing" card:** trainee picture, card name, scenario · distance · style, chips (Live, the date,
     the goal), a turn progress bar with "about N min left", and the rating so far next to the last career's.
   - **Stats:** five bars against their caps, with value/cap.
   - **Tiles:** energy %, mood, skill points, songs n/18.
   - **The last decision** in one line, with its reason (gains, rainbows, failure, margin over the runner-up).
   - **A bottom panel** with tabs: **Activity** (B's story feed: "Trained Speed", "Won Satsuki Sho", "Bought
     Focus"), **Log** (the raw bot output) and **Problems** (pauses and their frames). A status dot sits at the
     right.
   - **When idle:** the last career's result card and the Start / Go Live buttons (today's controls, unchanged in
     what they do).
3. **Careers** (was History): today's rating chart, then each career as a picture card with chips (rank, rating,
   songs, date, trainee).
4. **Roster:** trainees as picture cards with chips (distance, style, best rank, careers played). Clicking one makes
   it the active profile's trainee only if the existing profile code supports that; otherwise the page is view-only.
5. **Settings rebuilt like Real.** Sections:
   - **Appearance:** everything in the approved mockup. Themes as colour strips (Midnight, Turf, Dirt, Sakura,
     Trophy Blue, Gold Ship, Grand Live, Light, + custom), accent colours, interface grid, colourful icons, app font
     tiles, corner radius, border thickness, rainbow border, window opacity, solid when focused, background (None /
     Trainee / Track / Add) with dim, blur and glass, pause when unfocused, logo watermark, animations on/off, speed
     and style, button sound, career-end fanfare, the title bar options, and Advanced (the 9 colours, layout and
     spacing, reset all).
   - **Window:** always on top, keep over the game's side panel (exists), save window size (exists), start with
     Windows.
   - **Bot:** the existing switches, each one row: the speed-ups (`career.packet_facilities`,
     `skip_empty_lessons`, `skill_visit_points`, `nav.reuse_obs_s`, `nav.still_s`), borrow a followed trainer's
     legacy (`career.guest_legacy`), packet recording (`packets.enabled` / `read_state`), buy skills, use alarm
     clocks.
   - **Safety:** live permission as today; "Never spends carats" shown locked on.
   - **Hotkeys:** key chips for pause and stop (F8/F9).
   - **Notifications:** Discord webhook, Windows toast, sound on stop.
   - **Data:** open the runs folder, clear the picture cache.
6. **Trainee pictures.** Each trainee's portrait is downloaded once from GameTora's public image URLs (the same
   source UmaLauncher uses) into the app's data folder and served locally. With no picture, a coloured tile with
   the initials stands in. Only the trainee/character id is sent: no account data.

## Non-goals

- No change to how the bot plays, decides or is started. Start runs the shadow, Go Live runs `umabot loop`, and
  Stop works as today. The Bot settings only write the config keys that already exist.
- No new bot features, and no scenario other than what exists.
- No framework or build step (approach A).
- The speed-ups stay off by default. The Bot page shows them; the owner turns them on.

## Anti-goals (a failure even if it looks good)

- The app getting in the way of the bot: slow polling, a lock on the run DB, or a crash taking the bot down. The
  app only reads the run DB (read-only, `?mode=ro`, WAL-safe), and the bot runs as its own child process as today.
- Any path where a click in the app spends carats or sends input to the game. The app sends no input. Safety rules
  are unchanged and the carat lock is always shown on.
- Editing `config/umabot.yaml`'s `safety.dry_run`. Bot settings live in a file the app owns
  (`config/app_settings.json` for looks and the bot overrides). The app generates `config/app_dry.yaml` and
  `config/app_live.yaml` from `config/umabot.yaml` plus those overrides (call 1). `config/umabot.yaml` is never
  written.
- Losing what works today: Start/Stop, Go Live/Go Dry, the Safety permission, the history chart, profiles, the
  window placement over the side panel, hotkeys, background pictures/GIFs. Their existing tests keep passing.

## Constraints

- pywebview (WebView2) window, plain HTML/CSS/JS in `umabot/app/web/` (index.html, app.css, app.js),
  Python API in `umabot/app/api.py` (`AppApi`) and `window.py` (`DesktopApi`). The JS talks to Python only through
  `window.pywebview.api`.
- Live data comes from:
  - the run DB `runs/umabot.sqlite`, read-only. `turns.state_json` has year, turn, date_text, goal_text,
    goal_turns_left, energy, mood, stats, caps, skill_pts, concert_in, performance; `decisions` has turn, layer,
    chosen, inputs_json, rules_json; `careers` has career_id, started, ended, note.
  - the songs count from the career memory (where `songs_learned` is stored).
  - the bot child's stdout lines LoopBridge already turns into events.
- The Activity feed is built from the decisions table plus event lines (races, skills learned, career over). It is
  not a new logger.
- Polling at most once a second. Each query is bounded (latest turn row, last N decisions).
- WebView2 performance: animations use transform/opacity. Blur, glass and the rainbow border are toggleable, and
  "reduce motion" is honoured.
- The existing app tests (`tests/app`, 72) keep passing. New API methods get unit tests with a temporary run DB.
- Customisation settings persist in `config/app_settings.json` (AppSettings gains fields with defaults, so old
  files still load).

## Approaches considered

- **A. Restyle the existing app (chosen by the owner).** Keep pywebview and plain HTML/CSS/JS, rebuild the look on
  shared design tokens (CSS variables), add read-only API calls for the live data. Nothing to install, no build,
  working parts kept.
- **B. Rebuild the front end with React/Svelte.** Polished components come more easily, but it adds a build
  toolchain and rewrites a working app.
- **C. A native toolkit (Qt).** Loses the web styling Real's look depends on.

## Decided

- Approach A. Overview layout A (Dashboard), with B's story feed as the "Activity" tab. Customisation as mocked.
  Sections Home, Run, Careers, Roster, Settings.
- Real's look per `docs/research/real-app-style.md`. Pictures from GameTora, cached locally.

## Answers from the code review (builder check, 2026-11-17)

- **Songs.** `songs_learned` is in the `memory` table's JSON (`policy/memory.py`). Read the latest row per career, as
  `history.py` already does.
- **Roster is view-only.** There's no profile-switch API, and profiles are TOML files the app only reads.
- **Paused / Problems.**
  - Pauses come from the `events` table (kind `pause`, with the reason and the frame path).
  - The F8 pause shows up in the bot output as "paused with the pause key" / "resumed".
- **Activity feed.** Race placings aren't logged, so the feed says "Raced Satsuki Sho", not "Won". Logging placings
  would change the bot and is out of scope; it's a later feature.
- **Hotkeys are display-only.** They show the bot's own `safety.pause_key` / `stop_key` from the config the app
  uses, not the old `config/settings.toml`.
- **Fonts.** The Google Fonts link in `index.html` is removed (system fonts only).
- **Themes.** The old names (Graphite, Navy, Forest) stay valid alongside the new palettes, so old settings files
  and tests keep working.
- **Pictures.** Card art comes from `…/characters/thumb/chara_stand_{card_id}.png` (AkiraVD/uma-autoplay
  images.py) and icons from `…/icons/chr_icon_{chara_id}.png`. `data/roster.json` maps names to `card_id`.

## Calls made in this design (the owner can overrule)

1. **Bot settings apply to both Start and Go Live.** The app writes its own two configs from `config/umabot.yaml`
   plus the app's bot overrides: `config/app_dry.yaml` (`dry_run` forced true) for Start, and `config/app_live.yaml`
   for Go Live, as today. Start's command changes only in its `--config` path. `config/umabot.yaml` is never
   written.
2. **Changes during a live loop take effect from the next career.** The loop re-reads its config per career, and
   the Bot page says so in a banner while the bot is running.
3. **While watching (Start), the Overview shows "Watching · turn N"** from the career memory's `last_state` (a
   shadow run writes no `turns` rows), marked as a shadow run.
4. **Shadow careers are left out** of Careers, Roster and the "last career" card (note `shadow`).

## Left to the builder

- **Token names and CSS structure.** Theme definitions are data (one object per palette: bg, surface, surface-2,
  border, text, muted, accent, glow, danger, warning, success).
- **How the Run section relates to the Overview.** Proposal: Run keeps Start/Stop and the full log; the Overview
  gets the Dashboard. Avoid duplication by sharing components.
- **Which fonts.** System fonts only (Segoe UI, Bahnschrift, Consolas, Georgia, Trebuchet). No web fonts
  downloaded.
- **The rating-so-far estimate.** Proposal: the stat score from the existing rating tables, plus skills bought and
  the unique bonus. It's shown as "≈ rank" and labelled an estimate.
- **"About N min left".** Median turn time this career × turns left.
- **The track background art.** A CSS gradient/pattern, not an image.
- Every new API call is read-only on the run DB. Settings writes go through the existing SettingsStore.
