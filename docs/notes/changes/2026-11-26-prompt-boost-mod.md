---
date: 2026-11-26
type: change
area: claude-tooling
branch: restart
commit:
files:
  - ~/.claude/dev-mods/6386895b-36ef-4435-b5d1-a60dd6de75b5/prompt-boost/
related:
  - "[Master prompt](../../MASTER_PROMPT.md)"
---
# Prompt Boost mod for Claude Code

Part of the [changes for 2026-11-26](2026-11-26.md). Back to [Changes](README.md).

## What changed

- A Claude Code mod, **Prompt Boost**: a ⚡ bar above the prompt with **Boost next** (key `b`) and **Always** (key `a`),
  plus `/boost once | always | off`.
- A boosted message is sent as typed; a hidden checklist rides along (goal and done-condition, assumptions, context and
  skills, two approaches, rules, tests, edge cases, real checks, result-first answer). Text in `hooks/boost-text.ts`.
- Each boosted message gets a dim `⚡ Boosted · checklist attached` line under it, with **Show** / **Hide** for the
  exact text.
- Lives in this session's mods folder (outside the repo): it loads in this session only.

## Why

- The owner asked for a "master prompt button" that makes Claude dig deeper on a message. It borrows the habits of the
  project's [master prompt](../../MASTER_PROMPT.md) and the rules in [CLAUDE.md](../../../CLAUDE.md) without the owner
  retyping them.

## Checked

- Tests: `claude plugin test` 3 of 3 (once/always/off, the Boosted line on terminal and desktop); `claude plugin
  validate` passes. Live: the owner's boosted messages arrived with the checklist attached.
- Not checked: the Boosted line drawn in the desktop app; `tsc` (no Node on this PC).

## Related notes

- [Master prompt](../../MASTER_PROMPT.md), [CLAUDE.md](../../../CLAUDE.md)
- Reply style the checklist keeps: [ultra caveman default](../claude-memory/umabot-ultra-caveman.md)
- Followed by: [vault as second brain](2026-11-26-vault-second-brain.md)
