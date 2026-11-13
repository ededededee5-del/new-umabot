# Milestone 1: live verification (2026-11-12)

Game: Steam Global, windowed (client 1291x726), Grand Concert Career, Maruzensky [Hot☆Summer Night], Junior Pre-Debut.

## Dry run 1 (`python -m umabot run --dry-run --steps 70`)
Home (8 s) → Continue Career dialog, then unknown for 5 s → runner stopped with `unknown_screen` and saved the frame.
Fixes from this run: the unknown-screen stop became time-based (30 s, `unknown_seconds`), and the
Continue Career dialog became a known screen (`continue_career_title` template).

## Dry run 2 (`python -m umabot run --dry-run --steps 40`)
| Owner action (computer use) | Logged (1 line/s) |
|---|---|
| on the turn screen | career_turn ×5 |
| Training | training_preview ×5 |
| Back | career_turn ×5 |
| Skills | skill_list ×5 |
| Back | unknown ×1 (transition), career_turn ×3 |
| Lessons | event_dialogue ×1 (transition), lessons ×5 |
| Back | career_turn ×10 |

Result: every settled screen was named correctly. No clicks were sent (dry run). Single-frame misreads during
screen transitions → milestone 2 must require the same screen on 2 consecutive frames before acting.

## Other live checks
- `GameWindow.find()` finds the real window; `Capturer` returns a 1920x1080 frame (live tests pass).
- Window capture (PrintWindow) ignores the Claude app overlapping the game; the first screen-grab version did not.
- `Mouse.click` (real SendInput) advanced event dialogue 8 times at the intended spot.

## Decisions and deferred items (from the build ledger)

- Ruling: work on branch m1-foundation in place, no worktree — single-developer repo with one commit on main — cost if wrong: none, branch is isolated.
- Task 3: Ruling: tests for capture/input/hotkeys live in one file tests/platform/test_input_capture_hotkeys.py; Controls gained poll() (edge-detect) and Mouse/Controls take injectable sleep — needed to test without real time — cost if wrong: none.
- Task 4: Ruling: Capturer uses PrintWindow(PW_RENDERFULLCONTENT) on the game hwnd, with an mss screen grab only as fallback when the window capture is all black; grab() now takes the window, not a Rect — live capture via mss included the Claude app overlapping the game (Review Focus: never grab another app pixels) — cost if wrong: PrintWindow may return black in some game states; fallback covers it.
- Task 4: Ruling: fixtures captured in windowed mode (client ~1291x726) — full-screen switch is only in home-screen Options, unreachable mid-Career; add full-screen fixtures later — cost if wrong: templates may score lower on full-screen frames; Task 5 checks both when available.
- Task 4: Ruling: race_list fixture deferred — Races is locked before the debut; RACE_LIST detection moves to milestone 2 — cost if wrong: none for M1 (runner only logs screens). Added fixture folders lessons and loading (not in plan) because the bot will meet them every Career.
- Task 5: Ruling: template set is hdr_career/hdr_training/hdr_learn/hdr_lessons (screen header labels), rest_button, effects_button, close_button, carat_icon, home_team_rank instead of the plan names; skip/quick templates dropped from detection — Skip toggles between "Skip" and "Skip Off" and shows on every Career screen, so it cannot tell screens apart; they come back in M2 as click targets — cost if wrong: none.
- Task 5: Ruling: close_button and carat_icon search the whole game view [150,0,810,1080] — dialogs sit at different heights — cost if wrong: slower match (~ms).
- Task 6: Ruling: Ocr.read_text has multiline flag — single-line uses RapidOCR recognition only (~40 ms), multiline uses detection (~6-7 s on this CPU); digits_in_range split out as a pure function — cost if wrong: multiline speed must be fixed in M2 (event panels read once per event).
- Task 7: Ruling: ScreenId adds LESSONS; rules support forbidden templates (EVENT_DIALOGUE = hdr_career without rest/effects); POPUP is checked before event screens because a dimmed popup sits over them — cost if wrong: a popup over the turn screen without a Close button would read as the screen below.
- Task 7: Ruling: carat guard OCR fallback reads the whole game view in multiline mode (~7 s) only when the icon is absent and only before confirm clicks — cost if wrong: slower confirms until M2 speeds OCR.
- Task 8: Ruling: unknown-screen stop is time-based (unknown_seconds=30 s) instead of 5 frames — loading screens last ~10 s and dry-run sits on dialogs — cost if wrong: up to 30 s on a wrong screen before stopping (no clicks in M1).
- Task 8: Ruling: added CONTINUE_CAREER screen + continue_career_title template after live run 1 — cost if wrong: none.
- Final: Ruling: owns_point test written after the method (TDD order slip) — behaviour also covered by the RED->GREEN click/capture tests — cost if wrong: none.
- Final: Ruling: carat fixtures are Recover TP only, not Menu→Purchase Carats (missing ruling found by review) — Recover TP is the dialog the bot will actually meet (TP refill); Purchase Carats is a real-money shop the bot never opens; carat-confirm dialog fixture deferred to M4 (TP refill) — cost if wrong: guard untested on the confirm step until M4; Actor.confirm also checks OCR text.
- Final: Ruling: EVENT_DIALOGUE now only matches 'Support Card Event' banners; other event types (trainee/scenario events) read UNKNOWN until fixtures exist — fail-safe direction — cost if wrong: bot stops on those events until M2 adds their banners.
- Final: minor (deferred): M9 stall/unknown timers keep running while paused
- Final: minor (deferred): M10 digits_in_range drops misread letters ('l200'->200); reject non-digit chars in M2
- Final: minor (deferred): M12 DPI awareness set as an import side effect of window.py
- Final: minor (deferred): M13 corner failsafe uses primary monitor only
- Final: minor (deferred): M14 fixtures README lists 'loading' fixtures that were removed
- Final: minor (deferred): M15 duplicate commit message / duplicate ledger line for Task 6
- Final: minor (deferred): M16 thin hdr_career margin (0.894 vs 0.85) and no full-screen fixtures
- Final: minor (deferred): M17 Mouse can be built directly, bypassing make_mouse
- Final: minor (deferred): M18 RapidOCR INFO lines still print at engine load
