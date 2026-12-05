---
date: 2026-11-27
type: change
area: tooling (Studio app, outside the repo)
branch: restart
commit:
files: none in the repo; read-only review of %LOCALAPPDATA%\Programs\Studio (v1.4.2) and ~/.studio
related: STATUS.md, decisions.md
---
# Review of the Studio app: what to add, fix and tweak

Part of the [changes for 2026-11-27](2026-11-27.md). Back to [Changes](README.md).

## What changed

- Nothing in code. A read-only review of Studio, the owner's agent-team app. Findings were given to the owner in chat.
- The top findings, each confirmed against Studio's code and its run data:
  - **Overnight usage limit is not detected.** `autopilot.py` LIMIT_WORDS miss "You've hit your 5-hour limit".
    On 2026-11-26, 46 stages failed in 14 minutes, and the run then reported itself "done".
  - **Reports get lost.** `events.py` keeps the last `result` event. Specialists run in the background and send
    empty results, and the project's Stop hook adds its own. The Fix stage report ended up empty.
  - **Apply breaks on CRLF files.** `runner.py` writes `diff.patch` in text mode. The Fix patch has 523 `\r\r\n`.
  - **Old copies are never cleaned up.** `~/.studio/worktrees` uses 1.6 GB, including a 405 MB `.venv`.
  - **Full autonomy turns all permission checks off.** It uses `--dangerously-skip-permissions`, and the isolated
    copy is enforced only by the prompt. The carat and live-game rules rest on prompts only.
  - **Review missions can't run tests.** They are read-only, and their allowlist has no PowerShell rules.
  - **352 plugins load into every mission.** That includes 45 SessionStart hooks; `node` is missing in each
    `stderr.log`. The brief comes to 36 KB.
  - The front end has a dozen smaller bugs (contest view, Enhance mode switch, Sync now, Esc on stacked dialogs).

### Second pass (2026-11-28, Studio 1.4.4)

- 1.4.4 fixed: the usage-limit wait (it now waits for the reset), CRLF patches (saved as bytes), the choice of
  report, cleanup after Apply, and a Clean up page.
- Still open, each checked against `subagent_stats` in the run's `raw.jsonl`:
  - **The Lead ends before its specialists finish, and the mission is marked "done".**
    - `20261128-012203` (improve): 2 started in the background, 0 finished, 2 killed by the system. 16 files
      changed, and the report is "waiting for their reports".
    - `20261127-173204` (fix): 1 of 3 finished.
    - `20261127-223409` (speed): 2 failed at the usage limit, yet the stage counted as done.
  - **Closing Studio stops a running overnight run.** Studio closed at 01:36 on 11-28, and the overnight run stays
    "stopped" with no resume offered.
  - **Copies and branches are still left behind.** 2.8 GB and 4 `studio/*` branches. 0 of about 65 missions were
    ever applied.
  - **The vault hook writes into the real folder during isolated missions.** Edits made in Studio's copies are
    logged in the main folder's day log, and the Stop hook asks the Lead for a change note, which takes over its
    final report.
  - **STATUS "Now" still lists the 11-26 13:24 Studio mission,** which was stopped long ago.

- **Does Studio's work reach umabot? (2026-11-28)** Each `studio/*` branch was compared file by file with the
  main folder.
  - The 11-26 overnight run: 12 of its 13 files are in the folder, staged but not committed.
  - The 11-27 Fix (`c98b`) and the 11-27 overnight run (`6ff6`): not in the folder. `6ff6` holds 3,161 lines of
    code in 46 files, outside `.scratch` and `docs`, including input and plugin-tap code. It also adds 17 files under
    `.scratch/`.
  - On that branch's copy, `pytest -q -p no:cacheprovider -x` gave 4815 passed, 19 skipped and 329 deselected, in
    33 minutes. The run was given `--ignore=tests/datasets`.
  - The Studio updates panel (`f71c`) was never applied. Its branch also carries plugin state files (`.clawness/`,
    `.cto-toolkit/`).
- Fixed on 2026-11-28: [the vault hook leaves Studio's copies alone](2026-11-28-vault-hook-skips-studio.md).
- 2026-11-28: [Studio's tests, first run on Windows](2026-11-28-studio-windows-tests.md).

## Why

- The owner asked what Studio should add, improve or rework. Studio is the owner's main workspace for Umabot (see
  [decisions](../decisions.md), 2026-11-26).

## Checked

- Tests: none run (review only). Each claim above was checked with a file:line reference or a run log: campaign
  `~/.studio/campaigns/20261126-214357-0543.json`, run `20261126-215548-ff38`.
- Live: the Studio UI was viewed read-only at 127.0.0.1:8765.

## Related notes

- [Status](../../STATUS.md): the known gap about the Studio test command
- [Decision log](../decisions.md)
- [Home](../../../Home.md)
