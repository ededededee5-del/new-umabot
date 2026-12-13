---
date: 2026-12-13
type: handoff
---
# What's left of the December master prompt (2026-12-13), and how Gemini and Claude split it

For Gemini (and any new session). Read [00-READ-ME-FIRST / handoff 2026-12-09](handoff-2026-12-09.md) first for what
the bot is and the rules; this note is only what remains. Plan: `UMABOT_MASTER_PROMPT_2026-12.md`. Back to
[Home](../../Home.md), [STATUS](../STATUS.md).

## Progress: 23 % of items, 0 % of the done bar

Counted per master prompt item (half credit for items started but not finished):

| Phase | Items | Done | Left |
|---|---|---|---|
| P patch-day check | 5 | 1 (P5 runbook) | P1-P4 (live) |
| H clean the ground | 8 | 6.5 (H1-H5, H7, H8; H3 partly) | H6 (owner: the 11-24 career), H3 upkeep |
| E reliability, safety | 14 | 1 (E1) | E2-E14 |
| S speed | 17 | 0 | S0′, S-1…S-16 |
| R rank | 11 | 2.25 (R-1, R-2, R-5 plan) | R-3, R-4, R-5 build, R-6…R-11 |
| G Grandmasters | 8 | 5 (G1-G5 offline) | G6-G8 (live) |
| C Champions Meeting | 8 | 5 (C1-C4 offline, C8) | C5-C7 (live) |
| M meta loop | 8 | 0.5 (M1 built, not live-checked) | M1 live, M2-M8 |
| D game data | 3 | 3 | — |
| U desktop app | 9 | 0 | U1-U9 |
| T tests, quality | 7 | 0 | T1-T7 |
| A rework | 6 | 0 | A1-A6 |
| **Total** | **104** | **24.25 (23 %)** | |

**Done bar (none met yet; all need live runs):** a 48 h soak, then 50 careers in a row at ≥ 99 % finish; ≤ 45 min a
career (last: 41 min, 11-22); median rating ≥ 17,500 and SS+ in 30 % (last soak best 17,092); a CM run that claims its
rewards; a Grandmasters verdict from a live career (offline sim: no evidence it beats Grand Concert, see
[sim note](sim-2026-12-07-grandmasters-vs-gc.md)).

## Dated

- **CM23 League Selection opens 2026-12-14 22:00 UTC; Round 1 (locks the league) 2026-12-18 22:00 UTC.** League is
  Graded (owner, 12-09). Needs: one CM-mode Kitasan Black career (owner's yes), then C5 frames and C7 flow live.

## The split (so two assistants never edit the same files)

Both work on short branches off `restart` (`gemini/<item>` and `claude/<item>`), never push, and hand back a branch or a
patch with tests. Before starting an item, check the "Now" table in [STATUS](../STATUS.md) and add a line; never touch
an area another line names. All rules in [CLAUDE.md](../../CLAUDE.md) apply to both (carats, stop when unsure, never
loosen a test, master.mdb read-only, no live run without the owner's yes, keep source comments on copied code).

### Gemini: offline items with no game and no simulator tuning

Files: `umabot/app/` (desktop app), `.github/`, `tools/check*`, new `tools/backup*`, `umabot/core/config*` (validation
only), docs.

1. **E14** unpushed-work warning at session start (a hook or `tools/` script).
2. **T5** CI on the private repo (`.github/workflows/ci.yml`: ruff, mypy, `pytest -m "not slow and not live"`).
3. **T4** release gate (`tools/check` + replay + golden).
4. **T6** backup of what git doesn't hold (`datasets/`, `runs/umabot.sqlite`, git-ignored config), local only.
5. **A5** config validation for every YAML (`umabot.yaml`, `app_live.yaml`, scenario and CM configs), behaviour unchanged.
6. **U2-U9** desktop app pages: daily cap and play windows, Problems tab, decision breakdown, history and rating trends,
   CM page, scenario picker (Grandmasters behind a flag), notification settings, overlay (optional). U1 (Go Live live
   test) needs the game: leave it to Claude.
7. **A6** docs that drift (skill and older notes listed in the
   [hygiene note](changes/2026-12-07-hygiene-triage-incidents.md), H7 section).
8. **T3** coverage report for `policy/` and `perception/readers/` (report only; adding tests is welcome, loosening none).
9. Reviews: Claude will send Gemini its changes for an independent review before merging (and the reverse).

### Claude: the game, the bot's play, and the simulator

Files: `umabot/device/`, `umabot/navigation/`, `umabot/perception/`, `umabot/supervisor/`, `umabot/policy/`,
`umabot/sim/`, `config/screens.yaml`, `config/dialogs.yaml`, `config/cm/`, `tools/sim*`.

- **Live, each with the owner's yes:** P1-P4; the CM-mode Kitasan career, C5, C7; M1 dailies; G6-G8; U1; E11; S0′
  (time one full career); the 11-24 career (H6); then E13 (48 h soak) and the 50-career run.
- **Offline:** E2 (crash and boot loop), E3 (title and boot screens), E4 (unverified dialogs, real carat fixture), E5
  (misread retry behind an off switch), E6 (screen accuracy 99.5 %), E7 (silent failures visible), E8 (race retry),
  E9 (live approval as a code gate), E10 (phone alerts), E12 (locked-PC hygiene); S-1…S-16 (measure before and after,
  a speed change never changes a read or a decision); R-3…R-11 (simulator first: paired seeds, 300+ careers, a
  holdout, pass rule written before the run); C6; M2-M8; T1, T2, T7; A1-A4.

## Waiting on the owner

- Yes for live runs (above), the 11-24 career, the `prewipe/*` branches, GitHub default branch `app-desktop` →
  `restart`, the December card list (one game start with packets on), guide rows for Twin Turbo, Mr. C.B. and Shinko
  Windy.
