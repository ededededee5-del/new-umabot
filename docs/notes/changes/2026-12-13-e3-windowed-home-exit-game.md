---
date: 2026-12-13
type: change
area: perception (master prompt E3)
branch: claude/hopeful-heyrovsky-7c3b91
commit: see `git log restart..claude/hopeful-heyrovsky-7c3b91`
files: config/screens.yaml, config/dialogs.yaml, assets/templates/templates.toml, assets/templates/scout_tab_win.png, tests/fixtures/screens/home/live-20261126-*.png, tests/fixtures/dialogs/exit_game/, tests/navigation/test_dialogs.py, tests/fixtures/README.md, docs/incidents.md
related: [../../incidents.md, ../speed-review-2026-11-26.md, ../remaining-work-2026-12-13.md, ../../STATUS.md]
---
# E3: the 11-26 "title screen" stall was a windowed Home, plus Exit Game

Part of the [changes for 2026-12-13](2026-12-13.md). Back to [Changes](README.md).

## What changed

- **Diagnosis corrected.** The [incident](../../incidents.md) and the [speed review](../speed-review-2026-11-26.md)
  said the 11-26 dailies sat 16.8 min on the title screen. The run's 24 anomaly frames (the only ones that survived
  on disk) show otherwise: the title was tapped every time (`nav: tap_title: tap`), and the game then showed Home with
  the side Menu open, in the windowed 1291x726 client the reinstall had left. Scaled up to the reference frame, the
  "Scout" tab label scores 0.928 (its anchor wants 0.95) and the team-rank badge, now A1, scores 0.63, so Home read as
  unknown. Recovery's Escape on Home opened "Exit Game", which the registry didn't know; after a second Escape every
  "boot back" was refused (2 Escapes without a known screen), every ~10 s, until the restart budget ran out.
- **Windowed Home anchor.** New template `scout_tab_win` (the Scout label cut from frame 045419) and a last home rule
  `need [scout_tab_win, home_tab], forbid [setup_back]`. Scores measured on all 3,264 labelled dataset frames and every
  fixture: windowed Home 1.0, full-screen Home 0.928, any other screen at most 0.958 (Event Missions pages and the
  M7 missions frames, which their own earlier rules name first; checked: they still classify as missions).
- **`exit_game` dialog** (kind info, title "Exit Game", text "Are you sure you want to exit the game?"): taps Cancel,
  then Home. OK would close the game and is never the button. Verified on the real frame 045424.
- Fixtures: three windowed Home frames (`screens/home/live-20261126-045419`, `-050309`, `-051619`, three different
  banners) and `dialogs/exit_game/live-20261126-045424.png`, all scaled with `to_reference` like the bot does.

The other E3 screens were already taught before this round, each with a live fixture: the "N Turns to Reach Goal /
Start!" splash (`goal_splash`), the Uma Outing login page (`outing_login_bonus`), the daily Login Bonus pages
(`login_bonus`), the title screen (`title`), the career-start opening scene (`opening`, golden-d).

## Not done (needs a live frame)

- **Anniversary login bonus pages** (new in December): no frame on disk. If its lettering differs from "LOGIN BONUS",
  it shows as unknown and the bot waits, then restarts: safe, slow. Capture one at the next daily reset.
- **The inheritance scene with "Skip Off"** (r-m5 report, 11-15): no frame on disk. The `opening` rule needs the scene's
  skip icon; whether that icon shows when the toggle reads "Skip Off" is unknown.
- The windowed client itself: the owner set full screen again (registry). Running windowed stays untested beyond Home.

## Checked

- Tests: `tests/perception/test_screens.py` 572 passed (the three new Home frames failed before the rule: red, then
  green); `tests/navigation/test_dialogs.py -m "not slow"` 283 passed; the slow OCR fixture test for `exit_game`
  passed (real OCR reads the windowed dialog's title and prompt); `test_graph_catalogue.py` + `test_carat_guard.py`
  196 passed. ruff clean.
- Live: none (offline task). Next live dailies run should reach Home without recovery.

## Related notes

- [Incidents](../../incidents.md), [speed review 2026-11-26](../speed-review-2026-11-26.md),
  [remaining work](../remaining-work-2026-12-13.md), [STATUS](../../STATUS.md), [Home](../../../Home.md)
