---
date: 2026-12-07
type: change
area: simulator
branch: claude/rank-lane-73abbc
commit: bd48433
files:
  - docs/superpowers/plans/2026-12-07-r5-sim-friend-outings.md
related:
  - "[R-5 plan](../../superpowers/plans/2026-12-07-r5-sim-friend-outings.md)"
  - "[R7/R8 calibration](../sim-2026-11-22-r7-calibration-r8-speed-screen.md)"
  - "[master.mdb findings](../../reference/master-mdb-findings.md)"
---
# R-5 started: a written plan to model Light Hello and Riko Kashimoto's outings

Part of the [changes for 2026-12-07](2026-12-07.md). Back to [Changes](README.md).

## What changed

- [The R-5 plan](../../superpowers/plans/2026-12-07-r5-sim-friend-outings.md): the gap (live Stamina/Guts 10-20 %
  above the sim), what the simulator does today (generic recreation table, no friend outings), what the game data
  says (Light Hello 5 outings; Riko's outing events give energy, mood and Stamina/Guts), the questions to answer from
  the run DB first, the build steps (test-first), and the calibration pass rule written before any run.
- No code, no tuning.
- Follow-up (`f6aa0db`): the plan links back to this note, and the rank lane's four change notes carry their commit
  ids.

## Why

- Master prompt 2026-12, item R-5: model them before more tuning, and before the deck optimiser drops Riko.

## Checked

- Tests: none (a plan).
- Live: none.

## Related notes

- [Home](../../../Home.md)
