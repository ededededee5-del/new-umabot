---
date: 2026-11-26
type: change
area: claude-tooling
branch: restart
commit:
files:
  - tools/vault_log.py
  - tests/tools/test_vault_log.py
  - docs/templates/Change.md
  - docs/notes/changes/README.md
related:
  - "[Owner decisions](../decisions.md)"
---
# The vault as Claude's change log and second brain

Part of the [changes for 2026-11-26](2026-11-26.md). Back to [Changes](README.md).

## What changed

- [tools/vault_log.py](../../../tools/vault_log.py), a hook script (standard library only) with three modes:
  - `post` adds every file Claude edits or writes, and every fresh commit, to a day log `docs/notes/changes/YYYY-MM-DD.md`.
    The day log has properties, is linked from the [Changes hub](README.md), and links the day before.
    - Repo files are linked; memory files are linked through the `claude-memory` junction.
    - Worktree and outside files are named as plain text: Obsidian hides dot folders, so a link there would point nowhere.
  - `stop` asks once per turn for a change note when the session changed files other than notes since its last one (or
    for an update to that note when it covers the work).
  - `session` tells Claude at start that the vault is its second brain and lists the latest change notes.
- A [Change template](../../templates/Change.md), the [Changes hub](README.md), and links from [Home](../../../Home.md)
  and the [notes README](../README.md).
- `docs/notes/claude-memory` was a plain folder holding a stale copy of Claude's memory, dated 11-25 and missing that
  week's updates. It is a junction to the memory folder again, as CLAUDE.md describes, so memory notes in the graph are
  the live ones. The stale copy is kept in that session's scratchpad (`claude-memory-stale-copy`). It held nothing the
  live folder lacks.
- This note and two backfilled notes for today: [Prompt Boost mod](2026-11-26-prompt-boost-mod.md),
  [M7 dailies import order](2026-11-26-m7-dailies-import-order.md).

## Why

- The owner: "every single change you make, make sure to add it to obsidian so that i can grow my graph ... use
  obsidian as the second brain" (2026-11-26, [decision log](../decisions.md)).
- A hook does the logging by itself, so it never depends on Claude remembering. The change notes carry the meaning (what
  and why) and the links that grow the graph.
- Plain files instead of an Obsidian plugin or the Obsidian CLI. They work with Obsidian closed and need no API key. The
  CLI is installed but switched off (Settings > General > Advanced); it's optional.

## Checked

- Tests: `pytest tests/tools/test_vault_log.py`, 16 passed. They cover:
  - links, the day chain and the hub
  - dedup, the memory junction, worktree and outside paths
  - the Stop ask and that it never fires twice in a row
  - commits, the session context, and broken payloads
  - `install` on a copy of the real settings file: it adds the three hooks once and keeps everything else
- Pipe test: the `post`, `stop` and `session` commands, fed hook JSON the way Claude Code runs them, take about 0.1 s.
  From a worktree they still write to the main vault.
- Backfill: today's day log was written by the script itself.
- Installed by the owner on 2026-11-26: `python -I tools/vault_log.py install` added the three hook entries to
  `.claude/settings.json` (+33 lines, nothing removed). The guardrails keep that file the owner's to change.
- Live: the PostToolUse hook fired on Claude's own edit in the same session (its state file was rewritten without a
  manual call), and it logged the session's commits.
- Bug found live and fixed: two commits made in one shell command logged only the newer one, because the hook read
  just `HEAD`. Now it logs every commit of the last 5 minutes that isn't logged yet, oldest first; there's a test for
  it. Session scratch files (Claude's temp folder) are skipped as well; they're working files, not changes. And a day log edited by hand
  without a final newline no longer gets the next entry glued onto its last line (20 tests). An amended commit stays in the log under its old hash; the 2026-11-26 log marks the one case by hand.

## Related notes

- [Owner decisions](../decisions.md), [Home](../../../Home.md), [notes README](../README.md)
- [Obsidian graph memory](../claude-memory/umabot-obsidian-graph.md)
- [ADR 0011 tooling and config](../../adr/0011-tooling-and-config.md)
