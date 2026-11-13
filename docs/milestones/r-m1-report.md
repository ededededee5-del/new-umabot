# Restart M1 report: device, capture, calibration

Date: 2026-11-12. Branch `restart`. Plan: `docs/superpowers/plans/2026-11-12-restart-m0-m1.md`.

## Live run (owner's laptop, game at 1920×1080 borderless full-screen, title screen)

| Check | Result | M1 target |
|---|---|---|
| `umabot calibrate` | client 0,0 1920×1080; game 0,0 1920×1080; scale 1.000 | viewport detected |
| `umabot bench-capture --seconds 10` (WGC), run 1 | 27.0 distinct frames/s; frame age p50 47 ms, p95 63 ms | ≥ 10 fps, ≤ 100 ms |
| same, run 2 (after relaunching the game) | 29.5 fps; p50 31 ms, p95 62 ms; process RAM 122 MB | RAM ≤ 1.5 GB |
| PrintWindow fallback needed | never (0 fallback lines in a 3 s run) | – |
| `umabot tap --ref 960 940 --label "TAP TO START" --live` (dry_run off for this tap only, restored right after) | clicked at screen 961,939 through the Actor and carat guard; the game left the title screen for "Now Loading" | normalised taps land |

The game closing during the first session was the owner closing it, not the bot (the bot only captured frames).

## Tests

`.venv/Scripts/python tools/check.py` → ruff, ruff format, mypy --strict and pytest all pass (new code + the first
build's 463 tests). Slow OCR tests (`-m slow`) pass. The live capture test (`-m live`) is in
`tests/device/steam/test_live.py`.

## Metrics vs exit criteria

- WGC capture ≥ 10 fps: **met** (27–29.5 fps).
- Viewport detection + `calibrate`: **met** on the live game and on all full-screen fixtures; letterbox, pillarbox,
  blank and wrong-aspect frames covered by tests.
- Normalised taps through `Actor` + carat guard: **met** (live tap above; guard refuses taps and confirms on carat
  screens in tests).
- AnchoredTouch spike: see the section below.

## Known gaps

- Windowed-mode capture (client offset inside the window frame) is unit-tested but not yet checked live.
- The owner-activity pause and `reset_owner_reference()` exist; resuming after a pause is wired in M3 (supervisor).
- The daily runtime cap is in config; enforcement comes with the supervisor in M3.

## AnchoredTouch spike (Task 9, ~30 min of the 2 h box)

Script: `tools/spikes/anchored_touch.py` (throwaway; deleted after the final review because it clicked without the Actor or the carat guard; it remains in commit 522117a's history). Synthetic touch through
`CreateSyntheticPointerDevice` + `InjectSyntheticPointerInput` on the Home screen's side-panel tabs, game in front.

| Trial | Result |
|---|---|
| Control: one SendInput click on the Jukebox tab | switched the panel (tab green 30.7 vs -2.6 before) |
| 20 touch taps alternating Jukebox / Menu | every tap injected (API returned success); at most 1 changed the panel |
| 9 single-tab touch taps, state read after each | 0 of 9 changed the panel |
| Cursor | moved on 20 of 20 touch taps (Windows moves the cursor to the touch point) |

A first attempt targeted the Log tab, which is greyed out on the Home screen; the control click showed that, and the
trial was redone on Jukebox/Menu.

**Decision: reject.** The game (Unity, "Using Windows.Gaming.Input") does not reliably act on injected touch, and the
cursor moves anyway, so touch injection gives neither reliability nor a free mouse. The covered-window trial was skipped:
with the game in front already failing, it can't do better. SendInput with the game in front stays (ADR 0005).
