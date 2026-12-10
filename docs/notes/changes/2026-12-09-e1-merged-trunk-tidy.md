---
date: 2026-12-09
type: change
area: git
branch: restart
commit:
files: docs/STATUS.md, docs/notes/changes/2026-12-09.md, docs/notes/changes/README.md
related: 2026-12-07-e1-safety-fixes.md
---
# E1 safety fixes merged; trunk tidied

Part of the [changes for 2026-12-09](2026-12-09.md). Back to [Changes](README.md).

## What changed

- `fix/e1-safety` (the [E1 safety fixes](2026-12-07-e1-safety-fixes.md)) was merged with origin/restart, tested,
  pushed, and merged into `restart` as PR 2 (bdc089e), alongside the Grandmasters PR 1.
- Local `restart` dropped its unpushed merge 09f2975 (an older E1 merge whose result tree equals origin/restart's),
  and the clean `merge-restart` worktree in an old scratchpad was removed. The main folder is back on `restart`.
- STATUS "Now" line for E1 cleared; today's day log committed and linked from the changes hub.

## Why

- Owner, 2026-12-09: "merge and commit everything", after choosing a PR for the E1 merge.

## Checked

- Tests (merged E1 branch, before the PRs): 4824 passed, 4 failed, 660 deselected; replay 53 passed. Of the 4: three
  owned-card count tests fail on plain origin/restart too (the card list now has 55/53, tests expect 53/51: waits on
  the owner), one needs a wiped dataset image ([datasets after wipe](../claude-memory/umabot-datasets-after-wipe.md)).
- Live: none (no game run).

## Related notes

- [STATUS](../../STATUS.md)
- [2026-12-09 merges, push and handoff](2026-12-09-merges-push-handoff.md)
- [Home](../../../Home.md)
