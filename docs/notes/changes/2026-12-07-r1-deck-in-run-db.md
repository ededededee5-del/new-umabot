---
date: 2026-12-07
type: change
area: telemetry, career start
branch: claude/rank-lane-73abbc
commit: 9df5ee6
files:
  - umabot/telemetry/rundb.py
  - umabot/telemetry/career_report.py
  - umabot/policy/start.py
  - umabot/cli/main.py
  - tests/telemetry/test_rundb.py
  - tests/telemetry/test_career_report.py
  - tests/policy/test_start_policy.py
related:
  - "[Trainee runs (the six decks)](../../reference/trainee-runs.md)"
  - "[Speed and rank roadmap](../../superpowers/specs/2026-11-21-speed-and-rank-roadmap.md)"
---
# R-1: each career records its Support Formation deck in the run DB

Part of the [changes for 2026-12-07](2026-12-07.md). Back to [Changes](README.md).

## What changed

- Run DB: `careers` has a new `deck` column (TEXT, NULL when unknown). An existing `runs/umabot.sqlite` gains it on
  the next open (`ALTER TABLE`); its older careers read None. `RunDb.set_deck(career, name)` and `RunDb.deck(career)`.
  `open_career` now names its columns in the INSERT.
- `StartPolicy` takes `record_deck(career_id, deck)`. When Support Formation shows the plan's named deck
  (`career.select_deck`, `data/trainee_decks.json`), it records the plan's name (not the OCR text) once for the
  career. With no named deck nothing is read or recorded, as before.
- `cli/main.py` wires `record_deck=db.set_deck` (one line).
- `umabot career-report`: `CareerSummary.deck`, and the summary line gains "deck <name>" when one is recorded; older
  careers print the same line as before. It reads older run DBs (no `deck` column) read-only without error.

## Why

- Master prompt 2026-12, item R-1: per-trainee decks are the biggest rank lever (+533 to +1,237 in simulation), and
  career reports and calibration have to split by deck to check it live.

## Checked

- Tests: test-first; the 5 new tests failed before the change and pass after (tests/telemetry, start policy: 120
  passed). Full suite: see the commit message.
- Live: none. Next supervised career with `select_deck: true`: `umabot career-report` should print "deck <name>",
  and `SELECT career_id, deck FROM careers ORDER BY started DESC LIMIT 1` should name it.
- Calibration (`sim/calibrate.py`) can now filter careers by deck; it doesn't yet (a follow-up when a deck's careers
  exist).

## Related notes

- [Home](../../../Home.md)
