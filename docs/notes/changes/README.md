---
type: hub
tags:
  - changes
---
# Changes

Everything Claude changes in this project, kept in the vault so the graph grows with the work (owner, 2026-11-26). Back
to [Home](../../../Home.md) and the [notes folder](../README.md).

- **Day logs** (`YYYY-MM-DD.md`): every file Claude edits or writes, and every commit, one line each, written by the
  vault hook ([tools/vault_log.py](../../../tools/vault_log.py)). Each day links the day before, so the days form a
  chain.
- **Change notes** (`YYYY-MM-DD-<slug>.md`): one per task, started from the [Change template](../../templates/Change.md):
  what changed, why, how it was checked, and links to the notes it touches (specs, milestones, decisions, runs,
  memory). The Stop hook asks for one when a session changed files without writing it.
- Claude reads this folder as its second brain: at session start it is shown the latest change notes and searches the
  vault before it starts a task.

What the hook can't see: files changed by shell commands (`sed`, scripts). Commits made in those sessions are still
logged.

## Days

- [2026-11-26](2026-11-26.md)
- [2026-11-27](2026-11-27.md)
- [2026-11-28](2026-11-28.md)
- [2026-11-30](2026-11-30.md)
- [2026-12-01](2026-12-01.md)
- [2026-12-05](2026-12-05.md)
- [2026-12-07](2026-12-07.md)
- [2026-12-09](2026-12-09.md)
- [2026-12-13](2026-12-13.md)
