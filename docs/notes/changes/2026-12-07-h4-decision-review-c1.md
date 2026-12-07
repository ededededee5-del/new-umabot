---
date: 2026-12-07
type: change
area: rank, simulator
branch: claude/rank-lane-73abbc
commit: 0ab7211
files:
  - docs/notes/sim-2026-11-26-decision-review.md
  - docs/STATUS.md
related:
  - "[Decision review (sim note)](../sim-2026-11-26-decision-review.md)"
  - "[Speed and decision review, 11-26](2026-11-26-speed-and-decision-review.md)"
  - "[Speed and rank roadmap](../../superpowers/specs/2026-11-21-speed-and-rank-roadmap.md)"
---
# H4: the 11-26 decision review finished: projected-end rating (C1) rejected, C2 not run

Part of the [changes for 2026-12-07](2026-12-07.md). Back to [Changes](README.md).

## What changed

- [The decision review note](../sim-2026-11-26-decision-review.md) has its results: the C1 screen (750 paired careers,
  the five R7/R8 trainees on their own decks, `sim.choice_events` off) and the decision.
- C1 (`scorer.old_bot.project_end=true`, pace 0.8): pooled dP(>= SS) **+0.1 +- 0.7 pp**, dMean **+2 +- 15**,
  completion +0.0. Fails the screen rule written on 11-26 (needs a 2 SE gain), so no holdout.
- C2 (C1 + `rank_from_turn` 36) not run: the review only allowed it on top of a passing C1, and the earlier rating
  blend is on the rejected list.
- `project_end` stays off (its default). No code or config change.
- [STATUS](../../STATUS.md): a "Now" line for this lane.

## Why

- Master prompt 2026-12, item H4: the review had a pass rule but no results.

## Checked

- Tests: no code changed. The run used `tools/sim_ab.py` as committed at `ccb6f6e`.
- Live: none (simulator only).

## Related notes

- [Home](../../../Home.md)
- [Decision review](../sim-2026-11-26-decision-review.md)
- [R7/R8 calibration](../sim-2026-11-22-r7-calibration-r8-speed-screen.md)
