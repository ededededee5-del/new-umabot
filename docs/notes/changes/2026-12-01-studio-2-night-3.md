---
date: 2026-12-01
type: change
area: Studio (separate repo, C:\Users\edede\refined umabot\Studio)
branch: master plus w4-slice-3, ux4-slice-1, ux4-slice-2 (Studio repo, local only; no remote)
commit: c2ac4dc (Studio 1.9.0)
files: Studio studio/ (w4api, discordchan, bgsessions, ultrareview, questions, codeintel, winnative, cardtext, bundle, winmaterial, hooks, runner), studio/web (w4s3, winnative, quick, onboard, overnight4, looks4), tests, tools/visual.py, docs
related: 2026-11-30-studio-2-night-2.md
---
# Studio 2.0 night 3: W4 finished and UX4 (1.9.0)

Part of the [changes for 2026-12-01](2026-12-01.md). Back to [Changes](README.md).

## What changed

- **Owner's ruling "UX2 keymap wins":** the UX1 key rules now allow `keymap.js` its one key listener, and allow Escape only as a key that can never be bound. UX3's `components.js` menus may close on Escape.
- **Night test flake fixed:** a leftover overnight thread wrote into the next test's home, because `STUDIO_HOME` is process-wide. Test teardown now drains those threads.
- **Owner gate follow-ups:**
  - The visual harness seeds with a per-run proof.
  - Adding a project now needs the Studio window.
- **W4 slice 3** (W4 finished): usage sources, code-intelligence plugins, the Ultrareview gate and open questions. A Discord digest and background sessions are built behind off switches.
- **UX4 slice 1:** tray v2, quick composer, taskbar progress, file types, back/forward, pop-outs, workspaces, switching rules and presentation mode. Everything that registers with Windows is off by default.
- **UX4 slice 2:** tour, tips, what's new, offline help, overnight planner v2, Bedtime, Today, morning delivery, share card, export bundle and looks.
- **Studio master** is at **1.9.0**, commit `c2ac4dc`: 43 commits since 1.8.1.

## Why

- The owner asked for night 3 ("after this, work on night 3"): W4 plus UX4, under the [usage budget](2026-11-30-studio-usage-budget.md).

## Checked

- **Tests:** full suite after the merges gave 2,524 passed and 2 failed. Both failures were UX4 empty states, now fixed; their files re-run green (136 static, 29 browser).
- **Reviews:** 2 rounds per slice, about 43 findings fixed with regression tests. Among them:
  - an NTLM-leaking path on the launch route;
  - the Discord webhook file, which missions can no longer reach;
  - launch arguments for background sessions.
- **Live:** none. Windows features are tested with fakes, and Studio is not installed yet.

## Related notes

- [Studio 2.0 night 4 (2.0.0)](2026-12-01-studio-2-night-4.md)
- [Studio 2.0 night 2](2026-11-30-studio-2-night-2.md)
- [Studio usage budget](2026-11-30-studio-usage-budget.md)
- [Home](../../../Home.md)
