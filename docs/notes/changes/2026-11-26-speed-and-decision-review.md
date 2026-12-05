---
date: 2026-11-26
type: change
area: speed, decisions
branch: restart
commit:
files:
  - .claude/worktrees/m7-dailies/umabot/telemetry/rundb.py
  - tests/tools/test_sim_ab_own_deck.py
related:
  - "[Speed and rank roadmap](../../superpowers/specs/2026-11-21-speed-and-rank-roadmap.md)"
  - "[Timing baseline](../timing-baseline-2026-11-21.md)"
  - "[R7 calibration](../sim-2026-11-22-r7-calibration-r8-speed-screen.md)"
---
# Review: what makes the bot slow, and how good its decisions are (in progress)

Part of the [changes for 2026-11-26](2026-11-26.md). Back to [Changes](README.md).

## What changed

- `umabot/telemetry/rundb.py` (m7-dailies worktree): a comment line over 120 characters split in two, for the quick
  gate. No code change.
- `tests/tools/test_sim_ab_own_deck.py`: a test the decision review added for its simulator A/B on each trainee's own
  deck (work in progress; this note gets the outcome when the review ends).

## Why

- The owner asked for a review: what slows the bot, how smart its decisions are, and the best ways to improve both.
  The speed review starts from the [timing baseline](../timing-baseline-2026-11-21.md) (118.5 min a career). The
  decision review starts from the [R7 calibration](../sim-2026-11-22-r7-calibration-r8-speed-screen.md) and follows
  the [roadmap](../../superpowers/specs/2026-11-21-speed-and-rank-roadmap.md)'s simulator-first rule.

## Checked

- Tests: pending (full suite at the end of the review).
- Live: none.

## Related notes

- [Home](../../../Home.md)
- [Speed and rank roadmap](../../superpowers/specs/2026-11-21-speed-and-rank-roadmap.md)

- Follow-up fixes: [overnight safety fixes](2026-11-26-overnight-safety-fixes.md)
