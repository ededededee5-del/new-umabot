---
name: umabot-dev
description: How to develop Umabot, the screen-reading Umamusume Pretty Derby Career bot in C:\Program Files\New umabot. Use this skill for ANY work on that project, even small changes. It covers adding or fixing screen detection, cutting templates, capturing fixtures from the live game, OCR reads, clicks, the runner, scenario or decision logic, debugging misreads, unknown screens, stalls and the carat guard, and driving the game with computer use during development. Also use it when the user mentions their uma bot, Career automation, Grand Concert/URA/Unity Cup/Trackblazer logic, or screenshots of the game.
---

# Umabot development

Umabot plays Career mode on the Steam Global client by reading the game window and clicking.
The owner plays at **1920×1080 full-screen**. Design: `docs/superpowers/specs/2026-11-12-umabot-design.md`.
Milestone notes and every past decision: `docs/milestones/`.

## Rules, and why they exist

- **Never spend carats.** Carats are real money; the owner allows any other spending (TP, alarm clocks, items).
  Every Use/Confirm/OK/Buy/Train/Race click goes through `Actor.confirm()`, which raises `CaratBlocked`
  without clicking when `is_carat_dialog()` is true. Plain taps (advance dialogue, open a menu) use `Actor.tap()`.
  **Never add another way to click** (a new Actor method, a direct `Mouse.click`, pyautogui): a second click path
  is a hole in the guard that every future handler can fall through.
  When a legitimate dialog also shows carats (the Recover TP list always has a Carats row above Toughness 30, and the
  icon is still detected through the dimmed list behind a confirm), narrow what the guard *looks at*, not the guard:
  pass `Actor.confirm()` a frame masked to the row or dialog being clicked, so a carat inside that area still blocks,
  and refuse the click if its point is not inside that same area (otherwise the guard checks one row while the click
  lands on another).
  If a confirm dialog turns out to be the wrong one, press **Cancel** (design §8), save the frame and stop.
- **Only screen capture and OS input.** No memory reading, injection, packet hooks or game-server calls. The game
  runs CrackProof kernel anti-cheat. That's also why `process_exe` uses `QueryFullProcessImageNameW`, never
  `GetModuleFileNameEx`, which reads the target's memory.
- **Unsure means stop, not guess.** Unknown screen for `unknown_seconds`, a stalled frame, or an OCR number outside
  its range: stop and save the frame. A wrong number is worse than no number.
- **Dry run by default.** Real input only with `python -m umabot run --live` **and** `dry_run = false` in
  `config/settings.toml`. Never build `Mouse` directly in product code; use `make_mouse`.
- **Third-party bots in `C:\Users\edede\uma_ref` are read-only reference.** Never run, import or install them.
  Copying code is allowed (personal project): add `# Adapted from <owner/repo> <path> (<licence>)`.

## Layout

| Path | Job |
|---|---|
| `umabot/platform/` | `geometry` (1920×1080 reference frame), `window` (find/focus/`owns_point`), `capture` (PrintWindow), `input` (SendInput `Mouse`, `DryRunMouse`, failsafe), `hotkeys` (F8 pause, F9 stop, background listener) |
| `umabot/vision/` | `templates` (`TemplateLibrary.find/find_all`), `ocr` (`read_text`, `read_int`) |
| `umabot/screens/` | `ids.ScreenId`, `detect.RULES` (ordered: most specific first) |
| `umabot/safety/carat_guard.py`, `umabot/actor.py` | the carat gate |
| `umabot/runner.py` | loop: capture → detect → log; stall / unknown / error stops |
| `assets/templates/` | template PNGs + `templates.toml` (box, threshold, search) |
| `tests/fixtures/screens/<screen>/` | real captured frames, one folder per screen |
| `data/roster*.json/csv` | all trainees (`tools/export_roster.py`, `tools/merge_roster.py`) |

All coordinates in code are **reference-frame** pixels (1920×1080). Only `platform/` converts to screen pixels.
The PC layout: portrait game view at x≈150–960, side panel (Log / Choices) at x≈1040–1680, tab bar at x≈1760+.
See `references/screen-map.md` for every template and known region.

## Commands

```
.venv\Scripts\python -m pytest -q                         # fast suite
.venv\Scripts\python -m pytest -q -m "slow or not slow"   # + OCR tests (~1 min)
.venv\Scripts\python -m pytest -q -m live                 # needs the game open
.venv\Scripts\python -m umabot run --dry-run [--steps N]  # watch: prints the screen it sees each second
.venv\Scripts\python -m umabot capture <label> [--count N --every S]
.venv\Scripts\python -m umabot cut-template <frame.png> <name> x y w h [--threshold T]
.venv\Scripts\python .claude\skills\umabot-dev\scripts\check_margins.py   # template score margins
```

## Adding or fixing a screen (the core workflow)

1. **Get the game onto that screen** (computer use, see below) and capture 2+ frames:
   `python -m umabot capture <screen_id> --count 2 --every 0.5`. Captures land in `captures/<label>/`.
2. **Copy them into `tests/fixtures/screens/<screen_id>/`** and note them in `tests/fixtures/README.md`
   (date, window mode). Prefer full-screen frames; the owner's real setup is full-screen.
3. **Write the failing test first**: add the folder to `FOLDER_TO_ID` in `tests/screens/test_detect.py` and any new
   template to `EXPECTED` in `tests/vision/test_templates.py` (template → folders it must appear in).
4. **Pick an anchor** that never changes between runs: header labels ("Career", "Training", "Learn", "Lessons"),
   fixed buttons, dialog titles. Avoid character art, numbers, timers, notification badges and the Skip toggle
   (it flips between "Skip" and "Skip Off" and shows on every Career screen). Find coordinates by viewing a half-size
   crop of the frame and doubling, then `cut-template`. Widen `search` in `templates.toml` for dialogs that move.
5. **Add a rule** to `RULES` in `umabot/screens/detect.py`. Rules need **positive** anchors; a screen defined only by
   missing templates turns every half-drawn transition frame into that screen (this happened with event dialogue).
   Keep `CARAT_DIALOG` the first rule; new screens go after the carat, Continue Career and popup rules.
   Add a test that paints over the new anchor and expects UNKNOWN, so the rule can't pass by absence.
6. **Run `check_margins.py`**: every template should score ≥ its threshold (0.85) on its own screens and stay well
   below elsewhere (aim for ≤ 0.78). Then run the full suite.
7. Commit with the fixture, template and rule together.

## Reading numbers and text

- `Ocr.read_text(frame, box)` single-line mode is recognition only: ~40 ms. Use it for numbers and labels in known boxes.
- `multiline=True` runs text detection: ~6–7 s on this PC. Use only for panels such as the event Choices panel
  `(1060, 290, 580, 340)`. Always pass the RapidOCR flags explicitly (`ocr.py` does): RapidOCR remembers `use_det`
  from the previous call.
- `read_int(frame, box, lo, hi)` returns `None` outside the range. Pick tight ranges (stat 0–2000, SP 0–9999).
- Known boxes: stats row values at y 722–758 (Speed value `(310, 722, 52, 36)`), Skill Pts `(762, 724, 66, 36)`.

## Driving the live game during development (computer use)

- Load computer-use tools with ToolSearch, then `request_access` for **`umamusumeprettyderby.exe`** (the Start-menu
  name alone leaves the window masked). Bring it forward with `GameWindow.find().focus()` if needed.
- Safe to press: Skip, Quick, Back, Close, Cancel, Save & Exit (saves the Career; resume from Home → CAREER → Resume).
- **Never press**: Give Up, Delete Data, anything in Purchase Carats, the Carats row "Use" in Recover TP.
- Capturing a confirm dialog (race entry, item use, skill purchase) means opening it, capturing, then **Cancel**.
  Confirming spends the turn or the item; only do that when the owner's Career actually needs it.
- Before making a choice in the owner's Career, pick the option a sensible player would and tell the owner what you chose.
- Screen-grab captures can include other windows. Our capture uses PrintWindow, so the Claude app on top does not
  leak in, but clicks still need the game in front and uncovered (`Mouse` checks both).

## Gotchas learned the hard way

- PrintWindow returns the game's own pixels; the mss fallback is only used when the game is in front and uncovered.
- Single-frame misreads happen during transitions. Before acting, require the same screen on 2 consecutive frames.
- Races are locked before the debut; other event types (trainee/scenario events) have different banners than
  "Support Card Event" and read UNKNOWN until their fixtures are added.
- Windowed captures are upscaled and blurrier; template scores on them are lower than on full-screen frames.
- The owner plays borderless full-screen 1920×1080. If the game opens windowed, Alt+Enter and the title-bar maximize
  do nothing; `win32gui.ShowWindow(hwnd, SW_MAXIMIZE)` makes the game switch itself to full-screen (registry
  `HKCU\Software\Cygames\Umamusume` → `Screenmanager Fullscreen mode` 1). Full-screen fixtures are named `fs-*.png`.
