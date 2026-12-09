---
date: 2026-12-07
type: change
area: game data (data/, tools/export_*, tools/import_*, umabot/data/), patch-day runbook; minimal fixes in umabot/sim/skill_gain.py and umabot/telemetry/rundb.py
branch: claude/game-data-7d7931
commit: 048784b (run DB version), 16901c4 (sim style), 97c81d5 (patch diff), 6aadcb8 (tools), 2496065 (data), then the docs commit
files: Home.md, docs/STATUS.md, tools/export_catalog.py, umabot/data/catalog.py, umabot/data/patch.py, tools/import_owned_supports.py, tools/export_evolved_skills.py, tools/export_roster.py, tools/add_missing_skills.py, data/*, docs/runbooks/patch-day.md
related: ../../runbooks/patch-day.md
---
# December data refresh, patch diffing and data bugs (master prompt D1-D3, P5)

Part of the [changes for 2026-12-07](2026-12-07.md). Back to [Changes](README.md).

## What changed

- **D2 patch diffing.** `tools/export_catalog.py` is now the patch-day report. Each data version's folder in
  `data/catalog/` gets `tables.json` (every master.mdb table's columns and row count) and `meta.json` (write time,
  full sha256) next to `catalog.json`; `diff.md` lists name changes, **named** rows (shipped earlier with an empty
  name, filled in by the update), table and column changes, and the new items the bot's data files don't cover, each
  kind with the default the bot falls back to (`umabot/data/patch.py` `SAFE_DEFAULT`, checked in the code: a new
  trainee pauses at career start, a new skill is never bought, a new card is in no deck, a new race has no stamina
  floor, a new event is valued from the side panel or takes the top choice with the frame saved).
- **D1 December refresh** from a read-only copy of master.mdb (2026-12-07, sha `1ebfbaf3`):
  - catalog `data/catalog/2026-12-07-1ebfbaf3/`: 7 events added, 305 events named (Grandmasters' story), 2 skills
    renamed, 415 tables recorded;
  - roster: Shinko Windy, Mr. C.B. and Twin Turbo released (118 trainees). Daiichi Ruby and Symboli Kris S have names
    but no card data or banner yet;
  - simulator data: 3 trainees, 12 support cards (among them [Radiant] Mejiro Ramonu, [Chasing Eternal Glory]
    Progenitors and Guides, [Unyielding Resolve] Symboli Kris S); `data/races.json`: Grandmasters, Growth Race, WBC,
    SWBC;
  - skill rating table: 19 new skills (the new trainees' uniques and their inherited whites, Grandmasters' Wisdom of
    the Sun / Sea / Earth and their whites, Beautiful Form, Superb Gait, Divine Speed and their whites);
  - **evolved skills** are live since 2026-12-01 22:00 UTC (`skill_upgrade_description.start_date`): 236 of them, in
    the new `data/evolved_skills.json` (`tools/export_evolved_skills.py`) with card, potential rank and conditions.
    They are kept out of the shop's rating table (rarity 6, no cost);
  - owned cards: `tools/import_owned_supports.py` rebuilds `data/owned_supports.json` from a recorded login response.
    On the 11-22 capture's successor (run `20261123-234654-0e882549`) it reproduces all 53 cards of the 11-22 file
    exactly and adds 2 SR cards (Zenno Rob Roy, Oguri Cap). No capture after the 12-01 update exists: the December
    list needs one login with packets on (owner).
  - events: master.mdb has titles but no choice effects, so nothing was imported; the knowledge base has no new
    titles either (0 of 687). The 312 new titles are listed in the catalog's `diff.md`.
- **D3 data bugs**, each test-first:
  - read-only SQLite URIs: `catalog.py` and `event_report.py` were already fixed (`02c025e`); the four tools that
    still built `file:{path}?mode=ro` by hand (`export_roster`, `export_grand_concert`, `add_missing_skills`,
    `gc_master_findings`) now use `read_only_uri`, and a test scans `tools/` and `umabot/` for the hand-built form;
  - catalog order: the previous fix ordered by `catalog.json`'s mtime, which a git checkout resets; the write time is
    now kept in `meta.json`;
  - `SimUma.to_json` raises a `ValueError` naming the style, and `SkillGainSim.gain` answers None for a style the
    simulator can't run, before starting node (minimal change in the sim lane's file);
  - the run DB has a schema version (`PRAGMA user_version`, `SCHEMA_VERSION = 1`); a file from before is stamped, a
    file from a newer bot is refused;
  - `RunDb.last()` ordering by turn first is **left as it is**: `tests/telemetry/test_rundb.py`
    `test_last_is_highest_turn_latest_row` asserts it on purpose ("an out-of-order row never wins over a higher
    turn"), and changing it would loosen that test. Question for the owner below.
- Found on the way and fixed: master.mdb's new permanent ticket gachas (start 2023-02-24, end 2050) dated 89 trainees'
  first banner to 2023; a limited banner now dates a card (reproduces all 115 earlier dates). The exports wrote CRLF on
  Windows over LF files; every export and import tool now writes LF, and `add_missing_skills --write` appends
  with the CSV's own line ends (it forced CRLF onto the LF rating table).
- [STATUS](../../STATUS.md) has this lane's line and the owner's three open items; [Home](../../../Home.md) links the
  runbook.
- **P5 runbook** `docs/runbooks/patch-day.md`: notice the update, the data refresh, P1-P4 as a checklist, sign-off,
  and the design (not built: supervisor lane) for a loop that refuses an unchecked master.mdb sha or resource version.

## Why

- The 12-01 update brought Grandmasters, evolved skills, new trainees and cards; the bot's data was from 11-15/11-22.
- Master prompt phase D and P5; the M5 review and M10 shortcuts audit minors.

## Checked

- Tests: see the session report (full suite with `.venv\Scripts\python -m pytest -q`).
- Live: none (no live runs in this lane). The data diff was checked by hand: roster and sim data only add rows, no
  existing row changed; every skill in the rating table still matches master.mdb's name.

## Open

- Owner: one game start with packets on, then `tools/import_owned_supports.py` for the December card list.
- Owner: guide rows for Twin Turbo, Mr. C.B. and Shinko Windy if they should be raised (no plan = pause at start).
- Owner ruling: should `RunDb.last()` return the last row written rather than the highest turn? Today a misread high
  turn wins until the career ends; the other way an out-of-order low row would win. The test fixes today's choice.
- The supervisor lane: build the version gate from the runbook's section 7.
- Evolved skills: the valuer doesn't use them yet (which base skill each evolves is not in master.mdb's tables read
  here; check live before modelling).

## Related notes

- [Patch-day runbook](../../runbooks/patch-day.md)
- [STATUS](../../STATUS.md)
- [ADR 0010 game data](../../adr/0010-game-data.md)
- [M5 report](../../milestones/r-m5-report.md), [M10 shortcuts audit](../../milestones/m10-shortcuts-audit.md)
- [Home](../../../Home.md)
