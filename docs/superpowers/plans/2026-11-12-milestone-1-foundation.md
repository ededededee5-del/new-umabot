# Milestone 1: Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A bot skeleton that can find the Umamusume window, see it in a fixed 1920×1080 reference frame, click safely, tell the main Career screens apart, refuse any carat spend, and run a dry-run loop that prints what it sees.

**Architecture:** Python package `umabot/` with the layers from the design (§5.1): `platform/` (window, capture, input, hotkeys), `vision/` (templates, OCR), `screens/` (screen detection), `safety/` (carat guard), `runner.py` (loop). The brain comes in milestone 2. Every OS-touching class has a fake so the rest is unit-tested without the game. Live checks are separate tests marked `live`.

**Tech Stack:** Python 3.12, numpy, opencv-python, mss, pywin32 + ctypes (SendInput), rapidocr (ONNX Runtime), rapidfuzz, pytest.

**Spec:** [`docs/superpowers/specs/2026-11-12-umabot-design.md`](../specs/2026-11-12-umabot-design.md)

## Global Constraints

- **Never spend carats.** Any confirm dialog with a carat cost gets Cancel, and the bot pauses.
- Screen capture and OS mouse/keyboard only. No memory reading, injection, or network access to the game.
- Unsure → stop and save the frame. An OCR number that fails its range check is `None`, never a guess.
- All coordinates in code are in the **1920×1080 reference frame**; only `platform/` converts to screen pixels.
- All clicks go through `umabot/platform/input.py`. Dry run is the default; only `--live` sends input.
- master.mdb is read from a copy, read-only.
- Code copied from another bot gets a comment: `# Adapted from <owner/repo> <path> (<licence>)`.
- Python 3.12, venv at `.venv`. Tests: `.venv\Scripts\python -m pytest`. Live-only tests are marked `@pytest.mark.live` and skipped by default.

## Review Focus

- **Window minimised or behind another window** → focus restores it before any click, and capture never grabs another app's pixels (Task 2 test `test_focus_restores_minimised`).
- **Windowed at a non-16:9 size (e.g. 1307×730)** → reference mapping still lands clicks on the same game element; a >3% aspect mismatch is logged as a warning (Task 1 test `test_non_16_9_client_maps_inside_client`).
- **Mouse moved by the owner mid-run** (cursor in a screen corner) → the bot stops before its next click (Task 3 test `test_corner_failsafe_stops`).
- **Carat price on a button the brain wants to press** → guard returns Cancel even when the brain asks for Confirm (Task 7 test `test_guard_overrides_confirm_on_carat_dialog`).
- **Game frozen / loading forever** → identical frames for 60 s → runner pauses and saves the frame (Task 8 test `test_stall_pauses_and_saves`).

---

## File Structure

```
pyproject.toml                 package metadata, pytest config (markers: live, slow)
requirements.txt               pinned deps
umabot/__init__.py
umabot/__main__.py             CLI: run [--live|--dry-run], capture <label>, cut-template
umabot/config.py               Settings dataclass loaded from config/settings.toml
umabot/platform/geometry.py    Rect, reference<->screen mapping
umabot/platform/window.py      GameWindow: find, client rect, focus
umabot/platform/capture.py     Capturer: client area -> reference-frame BGR ndarray
umabot/platform/input.py       Mouse (SendInput) and DryRunMouse; jitter; corner failsafe
umabot/platform/hotkeys.py     Controls: pause/stop via F8/F9
umabot/vision/templates.py     TemplateLibrary: load PNG + TOML metadata, find()
umabot/vision/ocr.py           Ocr: read_text(), read_int()
umabot/screens/ids.py          ScreenId enum
umabot/screens/detect.py       detect_screen()
umabot/safety/carat_guard.py   carat dialog detection + guard_click()
umabot/runner.py               Runner loop: capture -> detect -> (log) -> act; stall detection
umabot/tools/capture_tool.py   save labelled frames; cut templates
config/settings.toml           defaults
assets/templates/templates.toml + *.png
tests/fixtures/screens/<screen_id>/*.png
tests/...                      one test file per module
```

---

### Task 1: Project skeleton and reference geometry

**Files:**
- Create: `pyproject.toml`, `requirements.txt`, `umabot/__init__.py`, `umabot/platform/__init__.py`, `umabot/platform/geometry.py`, `config/settings.toml`, `umabot/config.py`
- Test: `tests/platform/test_geometry.py`, `tests/test_config.py`

**Interfaces:**
- Produces: `Rect(left:int, top:int, width:int, height:int)` frozen dataclass; `REF_W = 1920`, `REF_H = 1080`; `ref_to_screen(pt:tuple[int,int], client:Rect) -> tuple[int,int]`; `screen_to_ref(pt, client) -> tuple[int,int]`; `aspect_mismatch(client:Rect) -> float`.
- Produces: `Settings` dataclass with fields `dry_run:bool=True`, `pause_key:str="F8"`, `stop_key:str="F9"`, `click_jitter_px:int=4`, `min_delay_s:float=0.25`, `max_delay_s:float=0.6`, `stall_seconds:float=60.0`, `failsafe_corner_px:int=5`, `captures_dir:str="captures"`; `load_settings(path:Path|None=None) -> Settings` (missing file → defaults).

- [ ] **Step 1:** Create `.venv` (`python -m venv .venv`) and `requirements.txt` with: `numpy>=2.0`, `opencv-python>=4.10`, `mss>=9`, `pywin32>=306`, `rapidocr>=3`, `onnxruntime>=1.18`, `rapidfuzz>=3`, `pytest>=8`. Install. `pyproject.toml`: package `umabot`, pytest `testpaths=["tests"]`, markers `live` and `slow`, `addopts = "-m 'not live'"`.
- [ ] **Step 2: Write failing tests** in `tests/platform/test_geometry.py`:
  - `test_fullscreen_identity`: client `Rect(0,0,1920,1080)`: `ref_to_screen((960,540)) == (960,540)`.
  - `test_windowed_offset_and_scale`: client `Rect(242,141,1307,735)`: `ref_to_screen((0,0)) == (242,141)`; `ref_to_screen((1920,1080)) == (242+1307, 141+735)`; `screen_to_ref(ref_to_screen((800,600))) ` within ±2 px of `(800,600)`.
  - `test_non_16_9_client_maps_inside_client`: client `Rect(0,0,1307,765)`: every corner of the ref frame maps inside the client; `aspect_mismatch(...) > 0.03`.
  - `tests/test_config.py::test_defaults_when_missing` and `test_toml_overrides` (`dry_run = false` in a temp TOML → `Settings.dry_run is False`).
- [ ] **Step 3:** Run `.venv\Scripts\python -m pytest tests/platform/test_geometry.py tests/test_config.py -v`. Expected: FAIL (import errors).
- [ ] **Step 4:** Implement. Mapping scales x and y independently (`x * width / REF_W`), rounds to int. `aspect_mismatch = abs((w/h) / (16/9) - 1)`. Settings via `tomllib`.
- [ ] **Step 5:** Re-run. Expected: PASS.
- [ ] **Step 6:** Commit `feat: project skeleton, settings, reference-frame geometry`.

### Task 2: Game window

**Files:**
- Create: `umabot/platform/window.py`
- Test: `tests/platform/test_window.py`

**Interfaces:**
- Consumes: `Rect`.
- Produces: `class GameWindow` with `find(cls, title="Umamusume", exe="UmamusumePrettyDerby.exe", api=Win32Api()) -> GameWindow | None`, `client_rect() -> Rect` (screen coords of the client area), `focus() -> bool`, `is_foreground() -> bool`, `is_minimised() -> bool`. `Win32Api` is a thin class wrapping `win32gui`/`win32process` calls (`EnumWindows`, `GetWindowText`, `GetClientRect`, `ClientToScreen`, `IsIconic`, `ShowWindow`, `SetForegroundWindow`, `GetForegroundWindow`, process exe name), so tests pass a `FakeWin32Api`.
- On import (once), call `ctypes.windll.shcore.SetProcessDpiAwareness(2)` (ignore errors) so coordinates are physical pixels.

- [ ] **Step 1: Failing tests** with `FakeWin32Api`:
  - `test_find_matches_title_and_exe` (a "Umamusume" window from another exe is ignored).
  - `test_client_rect_uses_client_to_screen` (client 0,0,1307,735 at screen origin 242,141 → `Rect(242,141,1307,735)`).
  - `test_focus_restores_minimised`: minimised → `ShowWindow(SW_RESTORE)` then `SetForegroundWindow`; returns True when foreground afterwards.
  - `test_focus_fallback_minimise_restore`: if `SetForegroundWindow` leaves another window in front, the fallback minimises then restores and retries once; returns False if still not foreground.
- [ ] **Step 2:** Run, expect FAIL.
- [ ] **Step 3:** Implement. (Reference for the fallback: `C:\Users\edede\uma_ref\A\Magody__Umaplay\core\controllers\steam.py` and `AkiraVD__uma-autoplay\utils\window.py`.)
- [ ] **Step 4:** Run, expect PASS. Add `@pytest.mark.live test_finds_real_game_window` (asserts `find()` is not None and width > 600).
- [ ] **Step 5:** Commit `feat: find and focus the game window`.

### Task 3: Capture, input, hotkeys

**Files:**
- Create: `umabot/platform/capture.py`, `umabot/platform/input.py`, `umabot/platform/hotkeys.py`
- Test: `tests/platform/test_capture.py`, `tests/platform/test_input.py`, `tests/platform/test_hotkeys.py`

**Interfaces:**
- Consumes: `GameWindow`, `Rect`, `ref_to_screen`, `Settings`.
- Produces:
  - `class Capturer(window: GameWindow, grab=mss_grab)`, `frame() -> np.ndarray` (BGR uint8, shape `(1080,1920,3)`, resized with `cv2.INTER_AREA`/`INTER_LINEAR`). `grab(rect: Rect) -> np.ndarray` is injectable.
  - `class StopRequested(Exception)`.
  - `class Mouse(window, settings, controls, sender=SendInputSender(), rng=random.Random())`, `click(ref_pt: tuple[int,int], label: str) -> None`. Before each click: check `controls.check()` (raises `StopRequested` on stop, blocks while paused); failsafe: if the real cursor is within `failsafe_corner_px` of any screen corner → raise `StopRequested("failsafe corner")`; focus the window; add ±`click_jitter_px` jitter in ref space; sleep a random delay in `[min_delay_s, max_delay_s]` after the click.
  - `class DryRunMouse` with the same `click()` signature; records `(ref_pt, label)` in `.clicks` and never sends input.
  - `make_mouse(settings, live: bool, ...) -> Mouse | DryRunMouse` returns `DryRunMouse` unless `live` is True **and** `settings.dry_run` is False.
  - `class Controls(key_state=win32_key_down)`, `check() -> None`, properties `paused`, `stopped`; F8 toggles pause (edge-triggered), F9 sets stopped.
- [ ] **Step 1: Failing tests:**
  - `test_frame_is_reference_size`: fake grab returns a 735×1307 image → `frame().shape == (1080,1920,3)`.
  - `test_click_maps_and_sends`: fake sender records screen points; client `Rect(242,141,1307,735)`, jitter 0 → `click((960,540))` sends `ref_to_screen((960,540), client)`.
  - `test_corner_failsafe_stops`: fake cursor at `(0,0)` → `click` raises `StopRequested`, sender untouched.
  - `test_dry_run_never_sends`: `make_mouse(settings(dry_run=True), live=True)` and `make_mouse(settings(dry_run=False), live=False)` both return `DryRunMouse`.
  - `test_pause_toggle_and_stop`: fake key sequence F8 down/up → paused; F8 again → resumed; F9 → `check()` raises `StopRequested`.
- [ ] **Step 2:** Run, expect FAIL.
- [ ] **Step 3:** Implement. SendInput via `ctypes` with `MOUSEEVENTF_MOVE|MOUSEEVENTF_ABSOLUTE|MOUSEEVENTF_VIRTUALDESK` then LEFTDOWN/LEFTUP (normalise to 0..65535 over the virtual screen). `mss_grab` uses one `mss.mss()` instance per Capturer.
- [ ] **Step 4:** Run, expect PASS. Add live test `test_capture_real_window_not_black` (mean pixel > 10).
- [ ] **Step 5:** Commit `feat: capture, safe mouse input with dry run, pause/stop hotkeys`.

### Task 4: Capture tool and first fixture set (needs the game)

**Files:**
- Create: `umabot/tools/__init__.py`, `umabot/tools/capture_tool.py`, `umabot/__main__.py`
- Test: `tests/tools/test_capture_tool.py`
- Create fixtures: `tests/fixtures/screens/<screen_id>/*.png`

**Interfaces:**
- Consumes: `Capturer`, `GameWindow`, `Settings`.
- Produces: `save_frame(frame, label: str, out_dir: Path) -> Path` (file `<label>/<YYYYmmdd-HHMMSS-fff>.png`); `cut_template(frame_path: Path, name: str, box: tuple[int,int,int,int], lib_dir: Path, threshold: float=0.85, search_pad: int=40) -> None` (writes `<name>.png` and adds/updates `[<name>]` in `templates.toml` with `box = [x,y,w,h]`, `threshold`, `search = [x-pad, y-pad, w+2pad, h+2pad]` clipped to the frame).
- CLI: `python -m umabot capture <label> [--count N --every S]`, `python -m umabot cut-template <frame.png> <name> x y w h [--threshold T]`.

- [ ] **Step 1: Failing tests:** `test_save_frame_writes_png_under_label`; `test_cut_template_writes_png_and_toml` (cropped PNG equals the box region; TOML has the box, threshold and clipped search area).
- [ ] **Step 2:** Run, expect FAIL. **Step 3:** Implement. **Step 4:** Run, expect PASS.
- [ ] **Step 5 (live, done by the session with computer use, game in full-screen 1920×1080 if possible):** capture at least 2 frames each of: `home`, `career_turn` (main training-choice screen), `training_preview` (a facility selected), `event_dialogue`, `event_choice`, `race_list`, `skill_list`, `popup_generic` (e.g. login bonus), `carat_dialog` (open Menu → Purchase Carats, capture, then Cancel; **press nothing else there**), plus one `windowed` frame of `career_turn` at a non-fullscreen window size. Copy them into `tests/fixtures/screens/<screen_id>/`. Note in `tests/fixtures/README.md` the date, game version shown on the title screen and window mode of each.
- [ ] **Step 6:** Commit `feat: capture tool and first screen fixtures`.

### Task 5: Template library

**Files:**
- Create: `umabot/vision/__init__.py`, `umabot/vision/templates.py`, `assets/templates/templates.toml` + PNGs cut from Task 4 fixtures
- Test: `tests/vision/test_templates.py`

**Interfaces:**
- Produces: `Match(name:str, score:float, box:tuple[int,int,int,int])` with `center -> tuple[int,int]`; `class TemplateLibrary(dir: Path)` with `names() -> list[str]`, `find(frame, name) -> Match | None` (OpenCV `TM_CCOEFF_NORMED` inside the template's `search` region, grayscale; `None` below its threshold), `find_all(frame, name, max_hits=10) -> list[Match]` (non-max suppression, IoU > 0.3 dropped).
- [ ] **Step 1: Failing tests:** synthetic: paste a random 40×30 patch into a noise frame at (500,300); `find` returns center within 1 px and score > 0.95; with the patch absent → `None`; `find_all` on 3 pasted copies returns 3. Fixture-based: for each template cut from fixtures (`career_turn_anchor`, `event_choice_anchor`, `home_anchor`, `skip_button`, `quick_button`, `carat_icon`), it is found in its own screen's fixtures and **not** found in every other screen's fixtures.
- [ ] **Step 2:** FAIL. **Step 3:** Implement; cut the six templates with `cut-template` from stable UI parts (title bars, fixed buttons, not character art). **Step 4:** PASS.
- [ ] **Step 5:** Commit `feat: template library with per-template search regions`.

### Task 6: OCR

**Files:**
- Create: `umabot/vision/ocr.py`
- Test: `tests/vision/test_ocr.py`

**Interfaces:**
- Produces: `class Ocr` (lazy-loads RapidOCR once), `read_text(img: np.ndarray, box: tuple[int,int,int,int] | None = None) -> str` (lines joined by `" "`, stripped), `read_int(img, box, lo: int, hi: int) -> int | None` (digits only, keep `0-9`; `None` if empty, unparsable, or outside `[lo, hi]`). Upscale crops 2× and convert to grayscale before OCR.
- [ ] **Step 1: Failing tests** (`@pytest.mark.slow`): render `"233"` and `"/1624"` with `cv2.putText` on white → `read_int(...,0,2000) == 233`; `read_int` on `"9999"` with `hi=2000` → `None`; blank image → `None`. Fixture test: on an `event_choice` fixture, `read_text` over the right-panel Choices region contains `"Friendship"`.
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS (`pytest -m slow tests/vision/test_ocr.py`).
- [ ] **Step 5:** Commit `feat: OCR wrapper that refuses out-of-range numbers`.

### Task 7: Screen detection and carat guard

**Files:**
- Create: `umabot/screens/__init__.py`, `umabot/screens/ids.py`, `umabot/screens/detect.py`, `umabot/safety/__init__.py`, `umabot/safety/carat_guard.py`
- Test: `tests/screens/test_detect.py`, `tests/safety/test_carat_guard.py`

**Interfaces:**
- Consumes: `TemplateLibrary`, `Ocr`.
- Produces:
  - `class ScreenId(Enum)`: `HOME, CAREER_TURN, TRAINING_PREVIEW, EVENT_DIALOGUE, EVENT_CHOICE, RACE_LIST, SKILL_LIST, POPUP, CARAT_DIALOG, UNKNOWN`.
  - `detect_screen(frame, lib: TemplateLibrary) -> ScreenId`: checks rules in a fixed priority list, most specific first: `CARAT_DIALOG` (always first), `EVENT_CHOICE`, `TRAINING_PREVIEW`, `CAREER_TURN`, `EVENT_DIALOGUE`, `RACE_LIST`, `SKILL_LIST`, `HOME`, `POPUP`; else `UNKNOWN`. Each rule is a list of template names that must all match.
  - `is_carat_dialog(frame, lib, ocr) -> bool`: `carat_icon` found inside the central dialog region `(560, 200, 800, 680)` **or** OCR text of that region contains "carat" (case-insensitive). Exception: race-result rival names (`"Jewel"`) are not carats; only the word "carat" counts.
  - `guard_click(frame, wanted_label: str, lib, ocr) -> str`: returns `"cancel"` if `is_carat_dialog`, else `wanted_label`.
- [ ] **Step 1: Failing tests:** every fixture under `tests/fixtures/screens/<id>/` is detected as that `ScreenId` (parametrised over files); a pure-noise frame → `UNKNOWN`; `test_guard_overrides_confirm_on_carat_dialog` (`guard_click(carat_fixture, "confirm") == "cancel"`); `test_guard_passes_normal_screens` (all non-carat fixtures return the wanted label).
- [ ] **Step 2:** FAIL. **Step 3:** Implement; add templates as needed via `cut-template`. **Step 4:** PASS.
- [ ] **Step 5:** Commit `feat: screen detection and carat guard`.

### Task 8: Dry-run runner

**Files:**
- Create: `umabot/runner.py`; extend `umabot/__main__.py` with `run`
- Test: `tests/test_runner.py`

**Interfaces:**
- Consumes: `Capturer`, `detect_screen`, `make_mouse`, `Controls`, `Settings`, `save_frame`.
- Produces: `class Runner(capturer, lib, ocr, mouse, controls, settings, clock=time.monotonic, sleep=time.sleep)`, `step() -> ScreenId` (one capture + detect + log line `"<time> <screen_id>"`), `run(max_steps: int | None = None) -> str` (returns stop reason: `"stopped"`, `"stall"`, `"unknown_screen"`). Stall: the frame's downscaled (64×36 gray) hash unchanged for `stall_seconds` → save frame under `captures/stall/` and return `"stall"`. `UNKNOWN` 5 times in a row → save frame under `captures/unknown/` and return `"unknown_screen"`. In milestone 1 the runner never clicks.
- CLI: `python -m umabot run --dry-run` (default) prints one line per step, about 1 step/s; `--live` is accepted but prints "no actions in milestone 1".
- [ ] **Step 1: Failing tests** with fake capturer/clock: `test_stall_pauses_and_saves` (identical frames, clock advances 61 s → `"stall"`, one PNG saved); `test_unknown_streak_stops` (5 noise frames → `"unknown_screen"`); `test_stop_key_ends_run` (fake controls raise `StopRequested` → `"stopped"`); `test_runner_never_clicks` (a `DryRunMouse` has no clicks after 20 steps).
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS, then the full suite `.venv\Scripts\python -m pytest` (and `-m slow`) is green.
- [ ] **Step 5 (live):** with the game open, run `python -m umabot run --dry-run` while moving through home → Career → an event; the printed screen IDs match what is on screen. Press F9 to stop. Record the result in `docs/milestones/m1-verification.md`.
- [ ] **Step 6:** Commit `feat: dry-run runner with stall and unknown-screen stops`.
