---
date: 2026-11-26
type: change
area: m7-dailies
branch: m7-dailies
commit:
files:
  - umabot/meta/dailies/
  - umabot/cli/main.py
  - umabot/supervisor/career_loop.py
  - assets/templates/event_missions_button.png
  - pyproject.toml
related:
  - "[M7 dailies plan](../../superpowers/plans/2026-11-21-m7-dailies.md)"
---
# M7 dailies: Tasks 6 to 9 (Team Trials, daily races, collect, policy and loop)

Part of the [changes for 2026-11-26](2026-11-26.md). Back to [Changes](README.md). Plan:
[M7 dailies](../../superpowers/plans/2026-11-21-m7-dailies.md), design:
[M7 dailies design](../../superpowers/specs/2026-11-20-m7-dailies-design.md), status: [M7](../../milestones/r-m7-status.md).
Follows on from [the import-order fix](2026-11-26-m7-dailies-import-order.md).

## What changed

- **Tasks 6 and 7** (written by an earlier session, committed here): the Team Trials flow and the daily race flow.
  - The row-pick test now pins down the real case. On both live frames the top row is locked, scoring 0.48 against a
    0.85 threshold, and the first unlocked row is at y 688.
  - Before, the test compared the top match with itself, so it couldn't fail.
- **Task 8, collect:**
  - The gift box's Collect All while green.
  - Then each Missions tab (Daily, Main, Titles, Special) and its Collect All.
  - Then the story event's tabs (Daily, Titles, Limited-Time).
  - A new `event_missions_button` template (own 1.0 on 7 frames, at most 0.49 elsewhere). On a day with no story event
    the event part is skipped instead of tapping an empty spot.
  - Pauses when a tab won't select, a Collect All stays green, a read stays unsure, or a screen or dialog has no step.
- **Task 9, the policy and its wiring:**
  - `DailyPolicy` runs the switched-on flows in order, from Home.
  - `umabot dailies [--live]` runs it as one bot run. Only a live run that ends OK marks the game day in the run DB.
  - `umabot loop` runs the dailies once a game day after a finished career, as a child process. A failure is notified
    and careers go on; the dailies aren't retried the same day.
- **Ruff `known-first-party`:** this fixes why the Stop gate kept failing on import order. A test written before its
  module had its import sorted as third-party.

- **Fixes from an independent review** (a fresh agent that hadn't written the code; 20 in-memory mutations):
  - *Must-fix:* the loop treated the stop key and the owner's input during the dailies as "careers go on". Now the
    stop key stops the loop, and the owner's input waits for idle (or stops the loop), as for a career.
  - A dailies run opened a career row, never ended it, and ended any career left open. Now `Bot(career_run=False)`
    keeps a row of its own and ends it on exit, and `current_career()` never returns a dailies row.
  - Tests that couldn't fail now can: the run DB's day record, the finished-career condition, a mission tab's
    Collect All cap, the missing Story Event row (now logged), a dialog on a collect screen, a stuck loading screen.
- **Recovery goes Home during the dailies:** `umabot dailies` sets `recovery.home: home`. The app's live config says
  `career_turn`, so a game restart mid-dailies would have booted toward a career screen that isn't there.
- **The input plugin is installed again:** the game and Hachimi were reinstalled after the wipe.
  - `umabot_input.dll` (built 2026-11-16, after the last plugin commit) is in `hachimi/`, and listed in
    `load_libraries`.
  - The owner's Hachimi config was backed up first; no other setting changed.
- Commits on `m7-dailies`: `4ec69dd`, `f3590ab`, `1fde40c`, `cdf318a`, `325e6c9`, `31bf185` (not pushed).

## Why

- The owner's 2026-11-21 rulings for M7 (the [decision log](../decisions.md)), the plan's Tasks 6-9.

## Checked

- Tests: `tests/meta`, `tests/supervisor`, `tests/cli`, `tests/telemetry` 519 passed (dailies flows 72);
  `tests/perception/test_templates.py` passed with the new template; ruff and mypy clean (171 files); every
  pre-commit check passed.
- Mutation checks:
  - the row-pick test: a locked row would have to score above 0.48 to match;
  - the CLI marking: each of live/OK/dry run decides the result.
- Not checked live: Task 10 (a live dailies run) needs the owner's OK.

## Related notes

- [M7 dailies plan](../../superpowers/plans/2026-11-21-m7-dailies.md), [M7 status](../../milestones/r-m7-status.md)
- [Owner decisions](../decisions.md), [Home](../../../Home.md)
