---
date: 2026-12-13
type: change
area: supervisor, cli, device
branch: claude/pensive-mcnulty-2fe677
commit:
files: docs/STATUS.md
related: ../remaining-work-2026-12-13.md
---
# Phase E offline round (E2, E5, E7, E8, E9, E10, E12): summary and what's left

Part of the [changes for 2026-12-13](2026-12-13.md). Back to [Changes](README.md). Plan:
[remaining work 2026-12-13](../remaining-work-2026-12-13.md) (Claude's offline E items), owner's 2026-12-13 "do
everything that doesn't need a live run". No live game, no game window touched.

## Done (one commit each, branch `claude/pensive-mcnulty-2fe677`, not pushed or merged)

- [E2 boot loop](2026-12-13-e2-boot-loop.md): evidence, boot grace for a re-created window, settle before restarts.
- [E9 live-approval gate](2026-12-13-e9-live-approval-gate.md): every live command needs a one-run token.
- [E10 phone alerts](2026-12-13-e10-phone-alerts.md): Discord or ntfy from `config/notify.local.yaml`, frame attached,
  career line, morning digest.
- [E12 long-run hygiene](2026-12-13-e12-long-run-hygiene.md): `umabot checkup` warns about lock, sleep, updates, disk,
  Discord.
- [E5 misread retry switch](2026-12-13-e5-misread-retry-switch.md): one retry behind `safety.misread_retry_once` (off).
- [E7 blind picks visible](2026-12-13-e7-blind-picks-visible.md) (part).

## Skipped: E8 (race retry gaps)

- Both gaps live in `umabot/policy/flows/race.py` (the rank session's area) and the master prompt says **fixture
  first**: no frame of a Try Again button on the placing or result screen exists (the run logs 11-16 only show the
  dialog path, which already works through the carat-checked confirm). `goal_retry_hook` pauses on purpose: "its tap is
  never sent blind".
- Left: capture that frame live (owner's yes), make it a fixture, then wire `goal_retry_hook` to `Confirm()` like
  `goal_retry` (alarm clocks only, three at most) and pass `goal_met` from the placing read against the goal.

## Waiting on the owner

- **Go Live needs an approval now** (E9): `umabot approve-live` in a terminal before Go Live or `umabot loop`, until
  the app writes one (Gemini, `umabot/app/`).
- O2: turn `safety.misread_retry_once` on or leave it off.
- O10: put a Discord webhook or an ntfy topic in `config/notify.local.yaml`.
- E2 live: two careers each with Hachimi `target_fps` and `ui_animation_scale` back to default; consider a bigger page
  file (this PC logs "low on virtual memory").
- This PC (E12 checkup): Windows Update active hours 13-2 leave 02:00-08:00 open; Discord open, not minimised.
- E7: may `umabot run` without `--trainee` refuse? Yes means the tests that use it get `--trainee` added.

## Checked

- Each item's tests were red first, then green; ruff and mypy clean on the touched folders. Test files run (one at a
  time, never the full suite): see each note.
