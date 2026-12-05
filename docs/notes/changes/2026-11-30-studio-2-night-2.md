---
date: 2026-11-30
type: change
area: Studio (separate repo, C:\Users\edede\refined umabot\Studio)
branch: master plus worktree branches (Studio repo, local only; no remote)
commit: in progress (see Studio docs/PROGRESS.md)
files: Studio worktrees under .claude/worktrees (W2 engine, UX2, overnight slices)
related: 2026-11-30-studio-usage-budget.md
---
# Studio 2.0 night 2: W2 + UX2, then W3 + UX3

Part of the [changes for 2026-11-30](2026-11-30.md). Back to [Changes](README.md).

## What changed

- Scheduled overnight run building Studio 2.0 under the [usage budget](2026-11-30-studio-usage-budget.md).
- Resumed the two agents stopped on the weekly limit (UX2 slice 1, W2 overnight slice 2); started W2 engine slice 3
  (AG27, AG12, AG11, AG29).
- UX2 slice 1 review: 2 medium (settings reload loop; unchecked layout keys saved raw) and 4 low, being fixed with
  regression tests.
- W2 overnight slice 2 (E01, E02, E05) committed its review fixes; round 2 reviews only that fix diff.
- W2 engine slice 3 is in progress: AG27 health commands, with the Claude page UI in `claude.js`.
- W2 engine slice 3 also has AG12 subagent frontmatter (`team.py`) and AG11 cache-friendly prompts, with tests.
- W2 overnight round 2 found 1 low-medium issue: rollback crashed when the save failed after every project had
  started. Fixed with a regression test.
- UX2 slice 1: all 6 findings fixed; round 2 is reviewing the fix diff. W2 engine slice 4 (C06, AF17, AF18, AF20) has started.
- Studio master gained the owner's Serpantinum look-and-sound plan (VO01–VO07, UX3) from another session.
- W2 engine slice 3 is now editing `runner.py` (AG29/AG11 wiring); that file is safety-critical, so its review runs on Opus.
- Serpantinum (VO01–VO06) came in as a request from another session. The VO01 clone is a download, and this
  unattended run has no yes from the owner in chat, so it is held and flagged. Only an opt-in pack scaffold is built.
- UX2 slice 1 is merged into Studio master as `74d996c`. Round 2 found 1 medium: in the narrow drawer, mini mode made the
  live list inert. Fixed in `1a5eeae` with a test. The merged worktrees stay on disk: removing them needs the owner's
  approval in this unattended run.
- W2 engine slice 4 has started C06, a natural-language router (`studio/router.py`). UX2 slice 2 is building (CC01, CD01,
  CD02, CD05, CE01, CE02, CF01, CF05, QH06).
- W2 overnight slice 2 is merged into Studio master as `ebbd98e`, with an import conflict in `server.py` resolved. The
  Queue baseline was re-shot in `53798bf`, after a visual diff showed only the 3 Queue shots changed. The full suite is
  running.
- In progress: AG29 auto mode (`runner.py`, its tests) and AF17 contradiction detector (`contradict.py`).
- Merged into Studio master: W2 engine slices 3 and 4, W3 slice 1, UX2 slice 2. Fixes on master: a data-loss bug
  (`read_json` moved good files aside on a Windows sharing violation, `dec70fb`); the claude doctor error had no Retry
  (`270df67`); the AG11 CLI probe ran while the PC slept (`f283896`).
- Held unmerged for the owner: `w2-windows` (1 test) and `w3-slice-3` (3 tests). Each has same-slice tests that assert
  behaviour the safety fixes removed. The agents were blocked from editing those tests, so the coordinator did not edit
  them either.
- A conflict on master needs the owner: UX1's key-handling invariant tests forbid what UX2 slice 2's keymap tests require
  (a document keydown listener in `keymap.js`). 2 tests are red until one side is changed.
- Later merges into Studio master: W3 slice 2 (stuck detection, model routing, DAG planner, peer review) and UX2 slice 3
  (user CSS behind a new `safety` layer). UX2 and W3 engine work is now all merged, except the held branches. UX3 slice 1
  (themes, gallery, theme-pack hook) is reviewed and waiting for the merge. UX3 slice 2 has started.
- Also held: `w4-slice-1`. The review found missions could add knowledge rules through Studio's local API. The owner
  gate and port deny rules are in, but the rest needs same-slice tests changed.
- **Final:** Studio master at **1.8.0**, commit `94fb6b2`, 124 commits since `c321409`. W2 + UX2 and W3 + UX3 are
  merged, apart from the held branches.
  - Last full suite: 1,990 passed, 4 failed. Two are a UX1-vs-UX2 test conflict, one is a suite-only flake, and one was
    fixed after the run.
  - 87 review findings fixed with regression tests: 65 on master, 22 on held branches.
- Held for the owner: `w2-windows`, `w3-slice-3`, `w4-slice-1`, `w4-slice-2`. The decision behind them is the owner gate:
  missions can call Studio's local API, and the gate costs LAN/phone writes.
- Not started: UX4, W5/UX5 (no 2.0 release), the rest of W4. VO01/VO02 Serpantinum is held because the clone is a
  download that needs the owner's yes.
- **2026-12-01, owner's "Yes, gate and merge":** the owner gate is adopted and the four held branches are merged.
  - Studio master is at **1.8.1**, commit `e880971`.
  - Writes that could widen mission rights now need the desktop window's per-launch secret. Stop and notes stay open.
  - About 25 tests were updated with approval; no safety assertion was weakened.
  - Integration suite: 2,291 passed. The 3 known failures remain: the UX1/UX2 keymap conflict and the night flake.
- Final results (versions, commits, tests, findings) go in Studio's `docs/PROGRESS.md` top report.

## Why

- The owner's plan: two waves per night, W2/UX2 (1.7.x) then W3/UX3 (1.8.x).

## Checked

- Tests: touched tests per slice; full suite once per merge batch.
- Live: none (no install while unattended unless no mission is active).

## Related notes

- [Studio usage budget](2026-11-30-studio-usage-budget.md)
- [Studio 2.0 night 3](2026-12-01-studio-2-night-3.md)
- [Studio 2.0 overnight (night 1)](2026-11-28-studio-2-overnight.md)
- [Home](../../../Home.md)
