---
type: runbook
updated: 2026-12-07
---
# Patch day

What to do after every game update, before the bot plays live again. Phase P and D of the
[December master prompt](../STATUS.md) (P1-P5, D1-D2). Back to [Home](../../Home.md) and [STATUS](../STATUS.md).

An update can break the mod stack (Hachimi Edge, CarrotBlender, `plugins/umabot_input`), change screens the bot reads,
change the packet schema, and add trainees, cards, skills, races and events the bot's data doesn't know. Work through
the checklist top to bottom. **Stop at the first box that fails** and tell the owner; nothing in it spends carats, and
every live step needs the owner's yes for that run (CLAUDE.md).

## 0. Notice the update

- [ ] The game asked to download data, or `master.mdb` changed:
  `C:\Program Files (x86)\Steam\steamapps\common\UmamusumePrettyDerby\UmamusumePrettyDerby_Data\Persistent\master\master.mdb`
  has a newer date than the newest folder in `data/catalog/`.
- [ ] Note the game's resource version. It is in the first responses of any packet capture
  (`data.resource_version`, also `data.res_version`; `10008790` on 2026-11-23).

## 1. Data refresh (offline, no game needed: D1, D2)

Every tool copies `master.mdb` first or opens the copy you give it read-only (`Path.as_uri()` + `?mode=ro`); never point
a tool that writes at the game's own file.

1. Copy master.mdb somewhere outside the repo, e.g. `copy "<game>\...\master.mdb" %TEMP%\master-YYYY-MM-DD.mdb`.
2. **Patch diff** (D2): `python tools/export_catalog.py %TEMP%\master-YYYY-MM-DD.mdb`
   - Writes `data/catalog/<date>-<sha8>/` with `catalog.json` (names), `tables.json` (every table's columns and row
     count), `meta.json` (write time, full sha256) and `diff.md`, the patch report:
     - names added, **named** (rows the client shipped earlier with an empty name and the update filled in: a new
       scenario's events), removed, renamed;
     - tables and columns added or removed, row count changes (a new scenario's `single_mode_*` tables);
     - **Not covered by the bot's data**: each new item the bot's data files lack, with what the bot does with it
       until the data is refreshed;
     - **All items the bot's data lacks**: counts per kind, and every trainee and card listed.
   - Read `diff.md` first. It decides which of the steps below have work in them.
3. **Roster**: `python tools/export_roster.py <copy>` then `python tools/merge_roster.py`. New trainees appear in
   `data/roster.json`, `roster.csv`, `roster_full.csv`. A trainee only counts as released once a limited banner lists
   it (`first_release`: permanent ticket gachas don't date a card).
4. **Simulator data**: `python tools/export_sim_data.py <copy>` (trainee base stats, unique skills, support cards,
   career race calendar) and `python tools/export_races.py <copy>` (race distances for the goal-ready floors).
5. **Skills**: `python tools/add_missing_skills.py --mdb <copy>` lists the skills the rating table lacks; add
   `--write` to append them. `python tools/export_evolved_skills.py <copy>` refreshes `data/evolved_skills.json`
   (evolved skills, rarity 6: never sold, kept apart from the shop's table).
6. **Owned cards**: the game's own list only, never typed by hand. With the owner's yes, start the game with the packet
   capture on until the home screen, then
   `python tools/import_owned_supports.py runs\<run>\packets.jsonl --mdb <copy>`; check the printed changes, then
   `--write`. If cards changed, rerun the deck optimiser (`tools/deck_optimizer.py`) for the trainees it affects.
7. **Events**: master.mdb has event titles but not their choices' effects, so it can't fill `data/events.json` (a
   record with no choices would break the database lookup). New titles show in `diff.md`. Import outcomes only from a
   source that lists them (`tools/import_kb_events.py` for the knowledge base, `tools/import_events.py --uma-guide`),
   then after the next careers run `umabot event-report`: the unknown-event rate should go back to 0.
8. **Trainee plans**: a new trainee has no plan in `data/trainee_plans.json` (the owner's guide,
   `data/trainee_guide.xlsx` → `tools/trainee_guide_to_json.py`), so a career with it pauses at the start. That stays
   so until the owner adds the guide row: the bot never invents a plan.
9. Run the tests: `.venv\Scripts\python -m pytest -q`. Commit the data on a short branch with a change note.

What the bot does with anything new until its data is refreshed (checked in the code 2026-12-07,
`umabot/data/patch.py` `SAFE_DEFAULT`):

| New item | Bot behaviour |
|---|---|
| Trainee | No run plan: career start pauses (`find_plan` raises `TraineeError`) |
| Support card | Not in `data/sim/support_cards.json`: the optimiser and simulator refuse it, no deck uses it |
| Skill | Not in the rating table: the skill shop never buys it |
| Race | No distance: the goal-ready stamina floors skip it; re-export before racing it |
| Event | Valued from the side panel's listed effects; with none, top choice (`EVENT-DEFAULT`) and the frame saved |

## 2. P1 Mod stack (game open, owner's yes)

- [ ] `umabot checkup` with the game open: no findings.
- [ ] Hachimi Edge loads (its overlay/log shows on start).
- [ ] `plugins/umabot_input` answers: `python tools/plugin_probe.py ping` replies (and `hit` names a UI object; never
  `tap` here).
- [ ] CarrotBlender sends packets: `umabot packets listen --seconds 120` shows `response` lines and `0 dropped`.
- [ ] If any of these breaks: **stop**. Updating game-side mod files is the owner's job.

## 3. P2 Career start (owner's yes for one supervised start)

- [ ] Scenario Select shows every scenario (five since 2026-12-01). `perception/readers/career_start.py` picks by the
  scenario's words; check it picks the configured one.
- [ ] One supervised career start to the first turn. Every screen that changed becomes a fixture in `tests/fixtures/`.

## 4. P3 Screens and templates (owner's yes)

- [ ] Record one supervised Grand Concert career with packets.
- [ ] Run the screen bench against it. Each screen whose template stopped matching (new banners, anniversary UI, login
  bonus, story-event popups) becomes a fixture and a fix.

## 5. P4 Packet schema

- [ ] `umabot packets turns <run>\packets.jsonl` on the new recording: every turn line matches the screen.
- [ ] A new scenario adds its own state block: write down which keys appear (the scenario plugin needs them).

## 6. Sign off

- [ ] Write a run note (`docs/templates/Run.md`) with what was checked, the resource version and the new catalog folder.
- [ ] Record the version as checked (section 7). Only then may the loop run live again.

## 7. Design: the loop refuses an unchecked game version (P5, not built)

Code for this belongs to `umabot/supervisor/` and `umabot/cli/main.py` (another lane's area); this is the design only.

- **What a version is.** Two keys, either of which changing means "patched":
  - `mdb_sha`: sha256 of `master.mdb`. Readable before the game starts and offline; it changes with every data update.
    `tools/export_catalog.py` already records it in `data/catalog/<folder>/meta.json`.
  - `resource_version`: `data.resource_version` from the first login response in the packet stream (needs packets on).
- **Where "checked" lives.** A run DB table, e.g. `game_versions(mdb_sha TEXT, resource_version TEXT, checked_at REAL,
  note TEXT)`, written only by an explicit owner step such as `umabot patchday --checked "<note>"` at the end of the
  checklist. Adding the table bumps `SCHEMA_VERSION` in `umabot/telemetry/rundb.py` (an older bot then refuses the file
  rather than writing into a schema it doesn't know).
- **The gate.** Before any live command (`loop`, `run --live`, `dailies --live`, the app's Go Live) takes the live
  lock: hash `master.mdb`; if that sha has no `game_versions` row, refuse to start with
  `game data changed since the last patch-day check: run docs/runbooks/patch-day.md, then umabot patchday --checked`.
  Once packets flow, compare `resource_version` with the row; a mismatch pauses (stop and save, as for an unknown
  screen) rather than playing on.
- **Not a bypass.** No config switch turns the gate off; offline commands (replay, sim, reports, the exports above) are
  never gated.
- **Tests first** (when built): a new sha refuses; a checked sha passes; a checked sha with a new resource version
  pauses; offline commands ignore it; the refusal names this runbook.

## Related

- Patch report tool: `tools/export_catalog.py`, `umabot/data/catalog.py`, `umabot/data/patch.py`
- The 2026-12-07 refresh: [change note](../notes/changes/2026-12-07-december-data-refresh.md)
- ADR 0010 (dated catalogs): [0010-game-data](../adr/0010-game-data.md)
