# 10 · The game's own data on your PC (master.mdb): the best source for exact Global numbers

The Steam client of Umamusume (Global) keeps its entire master database as a **plain SQLite file** on disk:
`<Steam>\steamapps\common\UmamusumePrettyDerby\UmamusumePrettyDerby_Data\Persistent\master\master.mdb`
UmaTools reads it with Python's standard `sqlite3` (`scripts/data/import-master.py`). Its hosted copy was built from Global client 1.35.3 (2026-10-31).

## Why it matters for UmaBot
Most numbers in this folder are community measurements, and several are JP values. master.mdb has the **official Global values**:
- `skill_data`: every skill's `grade_value` (rating points), rarity, conditions and effects. Costs are in `single_mode_skill_need_point`, and names/descriptions are in `text_data` categories 47/48.
- `single_mode_*` tables: career data such as training values per scenario and level, rank thresholds (`single_mode_rank`), scenario tables, event and story data, race programs, and the turn calendar.
  Names vary by version, so the script lists every table with its row count and columns.
- `text_data`: all English UI text, including (very likely) event titles and choice labels. Choice text is the gap UmaBot's `uma-data/FORMAT.md` says no machine-readable source covers.
- `succession_*`: affinity (compatibility) tables. `support_card_*`: card effects by level. `race_*`: tracks and courses.

## How to use it (for Claude Code)
1. `python tools/extract_master_mdb.py --game "C:\Program Files (x86)\Steam\steamapps\common\UmamusumePrettyDerby" --out master_export`
   (read-only: it snapshots the DB with `sqlite3.backup` and never writes to the game folder).
2. Open `master_export/tables.csv` and `text_categories.csv` to find the training-value, rank and event tables.
3. Rebuild `uma-data` from these where they're more exact than GameTora: training gains per scenario and level, skill grade values, and EN event text. Keep GameTora as the fallback.
4. Re-run after every game update (the file updates when the game patches).

## Notes
- Reading a local file the game already downloaded doesn't touch the game or its servers. It's the same thing UmaTools does.
  Still, keep the export private and don't redistribute the database.
- The Global and JP databases differ. Never mix them (UmaTools keeps separate `global.json` / `jp.json`).
- A prebuilt Global skill table from UmaTools' copy is already in `data/skill_rating_global.csv` (742 skills, 588 with costs).
