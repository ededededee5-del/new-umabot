---
date: 2026-12-07
type: note
area: process
branch: claude/hygiene-aa6d45
related:
  - "[Status](../STATUS.md)"
  - "[Overnight safety fixes](changes/2026-11-26-overnight-safety-fixes.md)"
---
# Studio and prewipe branch triage (2026-12-07)

Master prompt item H2. Every `studio/*` branch (all local; none is on GitHub) and the three `prewipe/*` branches,
compared with the trunk `restart` as it stands locally (`ccb6f6e`, the unpushed `wip:` commit, on top of `e73ea0e`
and `origin/restart` = `e9cf0d6`). **Nothing was merged or deleted: that is the owner's decision.** Back to
[Status](../STATUS.md) and [Home](../../Home.md).

How "in trunk?" was found: for each file the branch changed since its merge base, the branch's blob was compared with
`restart`'s (same / differs / not in trunk), and for files that differ, the branch's hunks were checked against the
trunk line by line. Tests: the branch's own new or changed test files, run on a detached copy of the branch with
`.venv\Scripts\python -m pytest -q` (the PC was short on memory, so not the whole suite).

## Summary

| Branch | Purpose | Files | In trunk? | Tests | Recommend |
|---|---|---|---|---|---|
| `studio/20261129-033910-3d06` and 10 more `studio/20261129-*` (identical trees `058e5fe`) | Studio baselines: "your uncommitted changes" snapshotted at the start of 11 missions on 11-29; no mission commit after any of them | 25 | Yes, all of it: an older state of what `ccb6f6e` committed. The only differences are newer on the trunk (`tools/vault_log.py` Studio handling and its test, two note links) | 56 passed, 11 failed: the 11-26 regression tests whose fixes the baseline doesn't have (the trunk has the same red tests, see below) | **drop** all 11 |
| `studio/overnight-20261126-214357-0543` | Studio overnight run 11-26, cycle 1 "Fix": the first half of the 11-26 safety fixes (live lock, career-loop errors, tap tests) | 13 | Yes: every file is the same as the trunk's or an older version of it (one blank line, one comment's dashes) | not run (superseded) | **drop** |
| `studio/20261127-173204-c98b` | Studio mission 11-27: "finish last night's half-built overnight safety fixes" | 28 | Partly. Its commit `58b8529` is the same change as `521ed47` on the 6ff6 branch (only the day log differs by 13 lines). New: input-interrupted handling, live lock held, loop heartbeat, start retry, screen ambiguity rules | 221 passed | **drop in favour of 6ff6**, which contains the same commit and more |
| `studio/overnight-20261127-202442-6ff6` | Overnight 11-27: the 11-26 fixes finished, then loop stall timeout, retry keeps the trainee, Stop spares Steam, letterbox tap mapping, master.mdb from a copy in tools, unsure reads | 73 (46 outside `.scratch/`) | No (see below) | 124 passed (all its new tests) | **cherry-pick, per commit** (below), after the fixes listed |
| `studio/20261126-184801-f71c` | Studio mission 11-26: a read-only "Studio updates" panel in the desktop app (Home > Studio) reading `~/.studio/feeds/umabot.jsonl` | 27 | Partly: its baseline commit (`tools/sim_ab.py`, `old_bot.py`, `turn.py`, GC `config.py`, two notes, two tests) is on the trunk already. Not in trunk: `umabot/app/studio_feed.py`, `tests/app/test_studio_feed.py`, the api/js/css/html hunks, a change note. It also adds `.clawness/` and `.cto-toolkit/` state files | 56 passed (`test_studio_feed.py`, `test_api.py`) | **cherry-pick `15c1f1e` without `.clawness/`, `.cto-toolkit/`, STATUS and CHANGELOG hunks**, if the owner still wants the panel. Otherwise drop |
| `prewipe/m7-dailies` (local and GitHub) | Snapshot of uncommitted M7 dailies work before the 11-24 wipe | 28 | Yes except 3 tests: the 8 templates, 15 fixture frames, templates.toml, dialogs.yaml, screens.yaml and screens.py lines are all on the trunk (`92ab451` and later). Not in trunk: 3 tests in `tests/app/test_builds.py` (gif link kept / cleared, wrong style refused), appended 11 times over by a runaway append | the 3 tests, added once to the trunk's file: 5 passed (with the 2 matching old ones) | **cherry-pick the 3 tests once** (by hand, one copy), then drop |
| `prewipe/restart` (GitHub) | Snapshot of uncommitted restart work before the wipe | 11 | Yes: the obsidian-markdown skill and the `.obsidian/` settings are identical on the trunk. Not in trunk: `.coverage` (a coverage data file) | none to run | **drop** |
| `prewipe/worktree-agent-a0b2a52e920ebae24` (GitHub) | Snapshot of an agent worktree: `tools/sim_tune.py`, a coordinate search on the Grand Concert weights over the 3-trainee knowledge-base panel | 1 | No. Superseded by `tools/tune_weights.py` and the five-trainee `sim_ab.py --trainee five --deck own` set. It shells out to PowerShell only to count live bot processes | none (no tests) | **drop**; the rank lane may take its "drop to 2 jobs while a live bot runs" idea |

So of 17 local `studio/*` branches, only two hold work the trunk lacks: **6ff6** (safety and loop fixes) and **f71c**
(the Studio panel). c98b is a subset of 6ff6.

## Things found on the way

- **The trunk already tracks `.clawness/` and `.cto-toolkit/`.** Five `.clawness/*.json|md` files and
  `.cto-toolkit/learning/patterns.jsonl` came in with `e73ea0e` ("wip: ... tool state"). They are plugin state, not
  project files. Proposal for the owner: `git rm --cached` them and add both folders to `.gitignore`.
- **`tests/test_screen_ambiguity_unknown.py` is red on the trunk: 5 failed, 39 passed** (with `test_vault_log.py`).
  `ccb6f6e` committed the regression tests without the `config/screens.yaml` and `screens.py` fixes, which live in
  `521ed47` (6ff6 and c98b). This belongs to E1 (the main session's `fix/e1-safety`).
- **Line endings.** `ccb6f6e` saved `umabot/device/steam/input.py`, `plugin_input.py`, `umabot/supervisor/career_loop.py`
  and `tests/device/steam/test_plugin_tap_no_double.py` with CRLF; the branches and the common base use LF. Every hunk
  in those files conflicts until they are converted back to LF.
- The 11 baseline branches show Studio snapshotting the working tree at every mission start without cleaning up the
  branch when the mission ends with no commit. A Studio-side follow-up, not an Umabot one.

## `studio/overnight-20261127-202442-6ff6`: code and security review

Reviewed with an independent read-only reviewer (code + security), then spot-checked here (finding 3 confirmed on
`umabot/cli/main.py`). Scope: `git diff restart studio/overnight-20261127-202442-6ff6 -- umabot tools config` and each
commit.

### Commits

| Commit | What | Verdict |
|---|---|---|
| `57e5d02` | Studio baseline (the 11-26 work) | drop: already on the trunk via `ccb6f6e`, apart from line endings |
| `521ed47` | finish the 11-26 fixes: input interrupted (`InputInterrupted`), live lock held for all live commands, loop heartbeat, start retry, screen ambiguity rules | cherry-pick, after replay proof for the ambiguity rule (finding 1) |
| `9dbcc78` | loop stall timeout per child, retry keeps the trainee, App Stop kills only python descendants, scroll not redone by mouse, uncertain input moves `last_click_t`, letterbox tap mapping, tools open master.mdb from a copy, missing `--config` refused | cherry-pick together with `63e1583` |
| `63e1583` | review round 1: stuck child visible to `umabot watch`, no reused-pid kill, watch ends the loop's child, tap refusals allow-listed | cherry-pick, lightly reworked (findings 3 and 5) |
| `08846fd` | unsure reads: ambiguous frames refused by navigator, bot and shadow; mood OCR trusted only at score >= 0.9; a training "+" between 0.45 and 0.52 reads unsure | rework: needs the replay and fixture numbers first (findings 1 and 2) |
| `86f3615` | speed-stage notes only | cherry-pick (docs) |
| `31a8691`, `3cc9003` | `.scratch/` simulator analysis scripts and outputs | drop (they also turn the empty `tests/kickoff_probe.py` into `.scratch/improve/c2.txt`) |

### Findings

1. **`umabot/navigation/navigator.py:945` (also `supervisor/bot.py`, `policy/shadow.py:218`), important.** The
   navigator now refuses any frame that matches two screens without a declared overlap. `config/screens.yaml` (lines
   64-66) says the dailies screens still match when dimmed under Story Unlocked, Daily Sale and the RP prompt, but only
   the `support_formation` and `result` overlaps are declared. A popup over `race_menu` or a `tt_*` screen would now
   stop the run: safe, but a likely live regression in dailies, and the dailies dataset can't test it.
2. **`umabot/perception/readers/turn.py:523`, `readers/training.py:309`, important.** Reads change (mood from OCR only
   at >= 0.9; a "+" at 0.45-0.52 is unsure, and 0.45 is the calibrated "absent" maximum) with no replay proof. The
   fix-stage change note says the wide replay run "is still going". Speed and rank standards require the
   same-read-on-every-frame proof; more unsure reads also mean more pauses.
3. **`umabot/cli/main.py:1036-1039`, important (confirmed).** When the loop can't kill a stuck child, it logs "could
   not be stopped", returns STALLED and the loop exits, which **frees the live lock while that child may still be
   playing**. A second bot could then start beside it (the 11-15 two-bot incident). The loop should keep the lock, or
   keep waiting, until the child is gone.
4. **`umabot/supervisor/bot.py:466-473`, important (not fully traced).** When an input is dropped or uncertain inside
   a committing step, the "intended" record is neither cleared nor checked. If the uncertain confirm did land, a later
   step or a resume can misattribute it.
5. **`umabot/device/steam/device.py:51`, important (test gap).** The letterbox fix reaches the tapper through a
   `hasattr` hook-up that no test covers; if it breaks, taps silently go back to the old mapping on non-16:9 windows.
   In `plugin_input.py` `_game_rect` (383-398) a stale game rect for the current window size only logs and maps over
   the whole window; refusing the tap would be safer. In practice the device recalibrates before clicking.
6. **`umabot/supervisor/watchdog.py:191`, nit.** Descendant pids are ended without re-checking their start time
   (only the top child is checked). Open the process handle first, then check.
7. **`tools/export_{grand_concert,races,scenarios,sim_data}.py:3`, nit.** Docstrings still say "or you pass a copy
   that is opened mode=ro"; the code now always copies.
8. **Tests, nit.** No test for navigator `confirm` or checkbox refusing an ambiguous frame; only the still-dialog path
   and the shadow loop are covered.

### Checked and fine

- No path taps or scrolls without the Actor and the carat guard.
- No double input: a tap or scroll the plugin received without replying raises "uncertain" and is never resent, by
  mouse or plugin; the mouse fallback runs only when the request never reached the plugin; an unlisted refusal counts
  as "may have run".
- Inputs held by the pause key are dropped, not sent after resume.
- App Stop ends only python processes under the bot (a real-process test with `ping.exe` standing in for Steam proves
  Steam survives); the stuck-child kill checks the pid's start time.
- master.mdb is always opened read-only from a temporary copy.
- No new network calls, shell strings or writes outside the repo or temp. The `.scratch/*.py` files are local
  simulator analysis; their only write is a JSON file named on the command line.

### Tests on the branch

- 19 files (cli, device, supervisor, tools): `100 passed in 15.19s`.
- `tests/navigation/test_overnight2_ambiguous_consumers.py`, `tests/perception/test_overnight2_unsure_reads.py`,
  `tests/test_screen_ambiguity_unknown.py`: `24 passed in 8.43s`.
- The tests read pin the behaviour; none loosens anything.

### Merging it

- A plain merge conflicts in 12 files (3 dated change notes and 4 test files add/add, the changes README, `main.py`,
  `input.py`, `plugin_input.py`, `career_loop.py`), mostly from the CRLF line endings above.
- Cherry-picking `521ed47` onward onto the trunk conflicts only in `input.py`, `plugin_input.py` and
  `test_plugin_tap_no_double.py`. Ignoring line endings, the one real difference is the `check()` return type
  (`input.py:79`, `plugin_input.py:328`: trunk `-> object`, branch `-> bool | None`); either works.
- Order: convert the four CRLF files to LF, cherry-pick `521ed47`, `9dbcc78`, `63e1583` (+ fix finding 3 and add a
  hook-up test for finding 5), `86f3615`; hold `08846fd` until the replay run. This overlaps E1, so it belongs to the
  session that owns `device/steam/`, `supervisor/` and `cli/main.py`.

## Related notes

- [Overnight safety fixes 11-26](changes/2026-11-26-overnight-safety-fixes.md)
- [Studio review 11-27](changes/2026-11-27-studio-review.md)
- [Incidents](../incidents.md)
- [Status](../STATUS.md)
