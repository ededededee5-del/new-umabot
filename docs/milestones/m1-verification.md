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
