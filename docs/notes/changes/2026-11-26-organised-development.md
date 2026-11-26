---
date: 2026-11-26
type: change
area: process
branch: restart
commit: c93f02e, a23e67c
files:
  - docs/STATUS.md
  - CLAUDE.md
  - Home.md
  - docs/PROGRESS.md
related:
  - "[Status](../../STATUS.md)"
---
# Development organised: one trunk, one status page, one rulebook

Part of the [changes for 2026-11-26](2026-11-26.md). Back to [Changes](README.md). Rulings in the
[decision log](../decisions.md). Follows [the vault as a second brain](2026-11-26-vault-second-brain.md) and
[M7 dailies Tasks 6-9](2026-11-26-m7-dailies-tasks-6-9.md).

## What changed

- **One trunk:** `m7-dailies` (24 commits: M7 dailies Tasks 1-9, the review fixes, the nav/tour career-row fix) is
  merged into `restart`, with three conflicts. Each was both sides adding lines, and both were kept. `restart` was
  fast-forwarded to it and pushed (29 commits). The local `m7-dailies` branch is deleted. Its worktree folder is
  detached and goes when that Claude session is archived.
- **One status page:** [STATUS](../../STATUS.md).
  - Sections: Now (one line per writer: Claude session or Studio mission), Next, Waiting on the owner, Known gaps,
    Latest numbers.
  - It is linked first from [Home](../../../Home.md).
  - [PROGRESS](../../PROGRESS.md) is the milestone history; its M7 line is up to date and its "Next" points to STATUS.
- **One rulebook:** a "How work is organised" section in [CLAUDE.md](../../../CLAUDE.md).
  - Read STATUS first and claim your area.
  - One trunk, short branches.
  - Studio is the owner's main workspace.
  - CLAUDE.md wins over any skill, plugin or playbook. The `/uma` skill still names `m7-dailies` as the usual branch;
    it comes from a plugin outside the repo.
- **Studio:** its Umabot playbook (`~/.studio/playbooks/umabot`) now starts with a "Start here" that points at
  CLAUDE.md, STATUS, the decision log and the change notes. Its decisions and architecture pages point at the repo.
  The original is backed up in that session's scratchpad.
- **GitHub branches:** 44 fully merged branches deleted, `m7-dailies` among them. Left on GitHub: `restart`,
  `app-desktop` (still GitHub's default branch) and the three unmerged `prewipe/*` snapshots. See
  [STATUS](../../STATUS.md) for what waits on the owner.
- **Vault hook fix:**
  - A change note written inside a worktree (`.claude/worktrees/<name>/docs/notes/changes/`) now counts as a change
    note. Before, the Stop hook kept asking for one that was already written.
  - Test added (21 vault-log tests).
  - The running hook is the main folder's copy, so the fix takes effect once `restart` moves forward.
- Memory: the progress note points at STATUS; its stale line about `warn-fix` and `ug-badge-fix` waiting on the owner
  is marked as stale (both were merged long ago).

## Why

- The owner, 2026-11-26: "the development of umabot feels really messy and unorganized". The audit found:
  - two lines of work and 49 GitHub branches;
  - status spread over memory, 29 milestone files, 27 specs and plans and chat;
  - overlapping rulebooks;
  - Claude sessions and a Studio mission editing at once with no coordination.
- That last one caused real damage today: a quick `nav` run closed the owner's career record (repaired, and fixed in
  `b2f0e1f`).

## Checked

- The full suite on the merged trunk: 4,690 passed, 1 failed, 660 deselected (65 min).
  - The one failure is `test_the_mid_career_goal_splash_is_named_too`: `FileNotFoundError`, because the dev-m4a image
    was lost in the wipe. It is a known gap, not a regression.
- ruff and mypy ran through pre-commit on every commit.
- Every GitHub branch was checked against the pushed `origin/restart` with `git merge-base --is-ancestor` before it was
  deleted.
  - 44 were fully merged.
  - The three `prewipe/*` snapshots each have one unmerged commit and were kept.
- The fast-forward touched none of the Studio mission's uncommitted files (`tools/sim_ab.py`, its test, its note, the
  day log). It ran no pre-commit stash.

## Related notes

- [Status](../../STATUS.md), [Decision log](../decisions.md), [Home](../../../Home.md)
- [Progress memory](../claude-memory/umabot-progress.md)
