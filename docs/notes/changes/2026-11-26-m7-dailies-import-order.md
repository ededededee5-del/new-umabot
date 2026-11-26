---
date: 2026-11-26
type: change
area: m7-dailies
branch: m7-dailies (worktree, uncommitted)
commit:
files:
  - tests/meta/test_daily_race.py
  - tests/meta/test_team_trials.py
related:
  - "[M7 dailies design](../../superpowers/specs/2026-11-20-m7-dailies-design.md)"
---
# M7 dailies tests: import order for the quick gate

Part of the [changes for 2026-11-26](2026-11-26.md). Back to [Changes](README.md).

## What changed

- In the `m7-dailies` worktree, `ruff --select I --fix` on `tests/meta/test_daily_race.py` and
  `tests/meta/test_team_trials.py`: the `umabot.meta.dailies` import moved into the first-party block. Nothing else.

## Why

- The Stop hook's quick gate (ruff on changed files) failed on these two new, uncommitted files and blocked the session.

## Checked

- Tests: ruff clean on all the new dailies files; `pytest tests/meta/test_daily_race.py tests/meta/test_team_trials.py`
  22 passed.
- Risk: the files are another session's uncommitted work; its next save could bring the old order back.

## Related notes

- [M7 dailies design](../../superpowers/specs/2026-11-20-m7-dailies-design.md), [M7 status](../../milestones/r-m7-status.md)
