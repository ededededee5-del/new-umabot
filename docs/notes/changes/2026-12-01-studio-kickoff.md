---
date: 2026-12-01
type: change
area: Studio (separate repo, C:\Users\edede\refined umabot\Studio) and UmaBot CLAUDE.md
branch: Studio master (kickoff merged); UmaBot restart
commit: Studio 7b01f53 (diff header fix), 31e0c05 (spec), 8514431 (plan), 762bf29 (Kickoff merge)
files: CLAUDE.md; Studio docs/superpowers/specs/2026-12-01-kickoff-design.md, docs/superpowers/plans/2026-12-01-kickoff.md, studio/kickoff.py and the kickoff branch
related: 2026-12-01-studio-2-night-4.md
---
# Studio Kickoff: new projects plan, get a team review, wait for the owner, then build

Part of the [changes for 2026-12-01](2026-12-01.md). Back to [Changes](README.md).

## What changed

- **The diff view's hunk header is fixed** (Studio `7b01f53`). A `display:flex` cell lost its `colspan`, so the `@@` line wrapped inside the line-number column.
- **The Kickoff design** is approved by the owner: approach A (Plan mode plus a whole-team review), stop and wait for approval.
- **The Kickoff implementation plan** has 7 tasks, built by one builder on the `kickoff` branch:
  - Add project asks "What do you want to build?" and can make the folder a git repo.
  - Every specialist reviews the plan.
  - Studio files a "Plan ready" Inbox item with Approve and build (owner-gated) and Change it.
  - Studio's text and specialists stop assuming UmaBot.
- **Review round 1** found no safety holes, 2 MED and 3 LOW. All are fixed, each with a test seen red first:
  - Approve takes only the plan in the final report.
  - The git box follows the folder.
  - Run again keeps the Kickoff.
  - The first commit survives signing and hooks.
- **Review round 2** (the fix diff) found one LOW, now fixed: the first commit uses an empty tree, so files the owner has staged stay staged and uncommitted.
- **Merged into Studio master** at the owner's word ("merge", 15:48, before the demo): `762bf29`.
- **UmaBot `CLAUDE.md`** now names the `uma-domain` skill (review LOW 3). Studio no longer hints UmaBot's skills to every project, so UmaBot's own file names it.

## Why

- **The owner:** adding a new project (a Roblox "Anime Crusaders X" bot) only registered the folder. It didn't plan anything, the team never reviewed it, and Studio was shaped around UmaBot.
- **Owner's choices (2026-12-01):** stop and wait after the team review, approach A, one builder.

## Checked

- **Tests:**
  - The diff fix has a browser test that was red before the fix and green after.
  - Kickoff's full suite: 2,861 passed, and 1 flaky test passed on rerun.
  - Round-1 fixes: 237 passed.
  - Full suite on master after the merge: 2,869 passed, 0 failed.
- **Live:** the owner's demo.

## Related notes

- [Studio 2.0 night 4 (2.0.0)](2026-12-01-studio-2-night-4.md)
- [Decisions](../decisions.md)
- [Home](../../../Home.md)
