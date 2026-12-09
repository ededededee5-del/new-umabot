---
date: 2026-12-07
type: change
area: safety (input, supervisor, navigation, CLI)
branch: fix/e1-safety
commit:
files: umabot/device/steam/plugin_input.py, umabot/device/steam/input.py, umabot/supervisor/bot.py, umabot/cli/main.py, umabot/navigation/navigator.py, config/screens.yaml, tests/supervisor/test_bot.py
related: 2026-11-26-overnight-safety-fixes.md
---
# E1 safety fixes: no double taps, pauses drop stale inputs, loop heartbeat, ambiguous screens are unknown

Part of the [changes for 2026-12-07](2026-12-07.md). Back to [Changes](README.md).

Master prompt 2026-12, item E1. Closes the four failing safety tests written in the
[2026-11-26 overnight safety review](2026-11-26-overnight-safety-fixes.md).

## What changed

- **A plugin tap that went out but got no answer is never sent again.** `PluginLink.request` now tells apart a send
  that failed (`PluginUnavailable`: nothing happened, the mouse fallback may run) from a request that went out whole
  but had no usable reply (`PluginDelivered`: the plugin may still run it). Tap, scroll and back turn
  `PluginDelivered` into `InputUncertain`; the bot then waits `UNCERTAIN_WAIT_S` (12 s, longer than the plugin's own
  start + release + vtap delays) and looks at the screen again instead of resending or clicking with the mouse.
- **An input decided before a pause is dropped.** When `controls.check()` reports it waited out a pause, the plugin
  and mouse paths raise `InputDropped`; the bot logs it and decides again from a fresh frame.
- **The bot handles `InputUncertain`, `InputDropped` and `InputInterrupted`** in `_step` (the old body is
  `_step_once`): each ends the step and the next one starts from a new look.
- **`umabot loop` beats the watchdog heartbeat** (`--heartbeat`), also while it waits between careers, and passes the
  file on to each career it starts, so the watchdog no longer sees a quiet loop as hung.
- **A screen that matches two rules is unknown.** The navigator treats a guess carrying `ambiguous_with:` as not
  known (stop and save the frame, never guess). Expected collisions are declared with `overlaps` in
  `config/screens.yaml` (Team Trials and daily screens over `result`, the generic dialog over Support Formation).

## Why

- A resent tap could press a button twice (two races entered, a dialog confirmed twice). A tap decided before a pause
  could land on a screen that changed while paused. Both break the stop-when-unsure rule.
- The loop heartbeat gap let the watchdog restart a healthy loop between careers.

## Checked

- Tests: the 11 regression tests from 11-26 pass, plus two new bot tests (uncertain input sent once and the clock
  advances ≥ 12 s; a dropped input is never clicked). Full suite: 4,669 passed; 87 failed only from running out of memory (five sessions testing at once) and pass alone (172 passed on rerun); 1 known dataset test (images lost in the 11-24 wipe). Replay: 53 passed.
- Live: not yet; next live run (owner's yes) should show no "looking again" loops in the log.

## Related notes

- [Overnight safety fixes 2026-11-26](2026-11-26-overnight-safety-fixes.md)
- [STATUS](../../STATUS.md)
- [Decision log](../decisions.md)
- [Home](../../../Home.md)
