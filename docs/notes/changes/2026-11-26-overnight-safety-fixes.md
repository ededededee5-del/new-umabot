---
date: 2026-11-26
type: change
area: safety (input layer, live lock, career loop, readers, screen classifier)
branch: studio/overnight-20261126-214357-0543
commit:
files: umabot/cli/main.py, umabot/supervisor/instance.py, umabot/supervisor/career_loop.py, umabot/device/steam/*, umabot/supervisor/bot.py, umabot/supervisor/recovery.py, new tests under tests/cli, tests/supervisor, tests/device/steam (in progress)
related: docs/STATUS.md
---
# Overnight fix stage: safety fixes from the 2026-11-26 review (in progress)

Part of the [changes for 2026-11-26](2026-11-26.md). Back to [Changes](README.md).

## What changed

- In progress. So far: regression tests that reproduce the review's findings (each fails on the old code).
  - Live commands other than `run --live` don't take the single-instance lock.
  - The career loop exits silently while waiting on a carat popup, and stops on a Windows start-failure exit code.
  - A plugin tap that times out is followed by a mouse click as well, so one decision makes two taps.
  - A pause during a click lets the tap fire after resume.

## Why

- The [speed and decision review](2026-11-26-speed-and-decision-review.md) and the overnight review found these with file:line evidence. Each one can send a tap that the Actor did not check, or can lose a night of careers.

## Checked

- Tests: each new test fails on the old code (debugger runs). Root causes are proven for the live lock, the career loop, the plugin no-reply fallback (the plugin finishes a tap that has started even after the bot gives up, `mainthread.rs:134-160`) and the pause inside click. Fixes are being built; results will be added here.
- Live: not run (overnight, no game).

## Related notes

- [Status](../../STATUS.md)
- [Home](../../../Home.md)
