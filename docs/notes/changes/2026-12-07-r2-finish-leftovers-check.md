---
date: 2026-12-07
type: change
area: rank, skills
branch: claude/rank-lane-73abbc
commit: 996213f
files:
  - docs/notes/sim-2026-11-21-r1-finish-leftovers.md
related:
  - "[R1 sim note](../sim-2026-11-21-r1-finish-leftovers.md)"
  - "[Laptop careers, 11-22](../run-2026-11-22-laptop-first-career.md)"
  - "[Decision log](../decisions.md)"
---
# R-2: spending the leftover SP at Finish is on and in effect

Part of the [changes for 2026-12-07](2026-12-07.md). Back to [Changes](README.md).

## What changed

- [The R1 sim note](../sim-2026-11-21-r1-finish-leftovers.md) gains a status check: `kb.finish_leftovers: true`
  since `bb90e80` (owner, 2026-11-22), loaded as True for every distance group, used on the last skill visit only.
- SP left at Finish: the two careers with R1 on (laptop, 11-22) left **23** and **4**, both under 30. The main PC's
  run DB has no finished career since the switch; its last 12 careers before it left 0-39, mean 19.2, three at 30+.
- R-2 marked done. No code or config change.

## Why

- Master prompt 2026-12, item R-2: confirm the switch is on and SP left < 30.

## Checked

- Tests: none needed (no code). Commands: `umabot career-report --last 12 --db <copy of runs/umabot.sqlite>`, and
  `load_scenario("grand_concert", d).kb().finish_leftovers` for each distance group.
- Live: none. Next finished careers: their career-report "SP left" should stay under 30.

## Related notes

- [Home](../../../Home.md)
- [Speed and rank roadmap](../../superpowers/specs/2026-11-21-speed-and-rank-roadmap.md)
