---
date: 2026-12-01
type: change
area: Studio (separate repo, C:\Users\edede\refined umabot\Studio)
branch: master plus w5-slice-1, ux5-slice-1, vo-slice-1, slow-sweep (Studio repo, local only; no remote)
commit: 2925c20 (Studio 2.0.0)
files: Studio studio/ (backups, crashreport, updater, update_boot, maintlock, w5api, autorules, hooks, runner, team), studio/web (w5, ux5, packs/serpantinum), tests, docs (RELEASE_NOTES_2.0, PROGRESS, serpantinum_*)
related: 2026-12-01-studio-2-night-3.md
---
# Studio 2.0 night 4: W5, UX5 and the Serpantinum pack (2.0.0)

Part of the [changes for 2026-12-01](2026-12-01.md). Back to [Changes](README.md).

## What changed

- **W5, polish and ship:**
  - signed backups and restore;
  - sealed local crash reports with a Fix mission;
  - a local updater (from a package file, with roll back) and the installer's rollback copy;
  - a transcript and timeline per mission, steadier progress, report export and mission search;
  - the Capabilities list, plugin doctor v2 (the Bun check for Discord) and a troubleshooting guide;
  - a migration gate: 1.4.8, 1.6.0 and 1.8.1 data loads under 2.0 unchanged.
- **UX5 slice 1:**
  - diff viewer v2 with Apply file, Apply hunk and Leave out;
  - a path picker, bulk actions, drag and drop;
  - automation rules (`studio_automation.json`, denied to missions);
  - theme packages, true black, a theme from a picture, print styles.
- **Serpantinum pack (VO01–VO06):** opt-in, with AGPL-3.0 files from the owner-approved clone. Two third-party sounds and a font were removed.
- **Slow browser test sweep:** owner-gate proofs for the probes; Appearance rows get Default and Reset.
- **Bug found by the full suite:** on Windows, quick saves of a specialist in one clock tick overwrote an earlier version in its history. Fixed with a regression test.
- **Studio master** is at **2.0.0**, commit `2925c20`: 46 commits since 1.9.0.

## Why

- The owner approved 2.0 (night 4) and the Serpantinum clone ("Yes, and i also approve of the demo"). The acceptance demo is at about 3pm today.

## Checked

- **Tests:** the full suite gave 2,840 passed and 1 failed. That failure was the history bug, now fixed (the W3 files: 204 green). The touched tests per slice were run too.
- **Reviews:** 2 rounds per slice; findings fixed with regression tests.
- **Live:** none yet. The demo is the live check.

## Open for the owner

- One slow dashboard test pins the pre-UX4 widget list.
- S07 is not built.
- The AGPL provenance of the pack's sounds.
- Two key calls: Alt+Left is Back, and the example chord is Ctrl+Alt+0.
- The merged worktrees are still on disk.

## Related notes

- [Studio Kickoff (after 2.0.0)](2026-12-01-studio-kickoff.md)
- [Studio 2.0 night 3](2026-12-01-studio-2-night-3.md)
- [Studio 2.0 night 2](2026-11-30-studio-2-night-2.md)
- [Studio usage budget](2026-11-30-studio-usage-budget.md)
- [Decisions](../decisions.md)
- [Home](../../../Home.md)
