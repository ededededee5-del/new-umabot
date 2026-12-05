---
date: 2026-11-28
type: change
area: tools (vault hook)
branch: restart
commit:
files: tools/vault_log.py, tests/tools/test_vault_log.py
related: 2026-11-27-studio-review.md, 2026-11-26-vault-second-brain.md
---
# The vault hook leaves Studio's isolated copies alone

Part of the [changes for 2026-11-28](2026-11-28.md). Back to [Changes](README.md).

## What changed

- `tools/vault_log.py` now knows where Studio keeps a mission's isolated copy: `<STUDIO_HOME or ~/.studio>/worktrees`.
  It has two new helpers for this: `studio_copies()` and `in_studio_copy()`.
- When a session works inside one of those copies, the hook now:
  - logs no file edits (`post`), including edits that point at a file inside such a copy;
  - logs no commits;
  - never blocks `stop` to ask for a change note.
- Normal sessions in the main folder, and Claude's own `.claude/worktrees`, behave exactly as before. The
  SessionStart context is unchanged.

## Why

- The [Studio review](2026-11-27-studio-review.md) found that edits made in Studio's copies were being logged into
  the owner's real folder (for example `2026-11-27.md` lines 30-35), even though that copy is meant to stay apart
  until Apply.
- The Stop block also made the Lead's last message a reply about the change note, so the mission report was lost.
  That happened in run `20261127-173204-c98b`, the 11-26 overnight Review, and others.
- Studio already writes its own mission notes into the vault. A change note written by the mission inside its copy
  still comes along when the owner applies it.

## Checked

- Tests:
  - 4 new tests in `tests/tools/test_vault_log.py`. Three failed before the fix; the fourth is a guard showing
    normal sessions still log and still ask.
  - `pytest tests/tools`: 103 passed.
  - `ruff check` and `ruff format`: clean on both files.
- Live: fed the real hook a Studio payload (cwd and file inside
  `~/.studio/worktrees/umabot/20261127-173204-c98b`). The day log stayed at 16 lines and `stop` printed nothing.

## Related notes

- [Studio review](2026-11-27-studio-review.md)
- [The vault as Claude's change log](2026-11-26-vault-second-brain.md)
- [Home](../../../Home.md)
