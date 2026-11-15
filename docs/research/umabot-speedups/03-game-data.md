# Game data sources

## master.mdb (what's in it, what isn't)
- SQLite DB the game downloads. Windows path (per community notes): `%USERPROFILE%\AppData\LocalLow\Cygames\umamusume\master\master.mdb` (Global Steam path may differ; check locally).
- Contains UI numbers incl. race data, skill data, support-card effects, lesson definitions.
- Does NOT contain career event outcomes (anything that shows "Connecting…" when viewed isn't in the mdb). Event outcomes on GameTora/GameWith are crowd-sourced.
- Source: zephyr's notes — https://git.sunturtle.xyz/zephyr/horse (see `doc/`; SQL dumps by date/region + notes; e.g. support-card hint joins via `single_mode_hint_gain`).

## Extraction tools
- rockisch/umamusu-utils — https://github.com/rockisch/umamusu-utils — MIT; `data` commands need master.mdb, `assets` need the meta DB; e.g. extracts skill data to JSON.
- kairusds/umamusu-utils (fork) — https://github.com/kairusds/umamusu-utils — adds `decrypt_meta.py`, `decrypt_assets.py`, `dump_meta.py`, texture extraction; JP-focused; license not stated. Implies assets are encrypted in current versions; master.mdb encryption not stated.
- rusty_uma_extractor (Rust crate) — https://docs.rs/crate/rusty_uma_extractor/0.1.0 — queries master.mdb; built/tested for Global on Linux; veteran data via live process memory.
- hakuraku `umdb/generate_db.py` — see 02.
- SimpleSandman/UmaMusumeAPI — https://github.com/SimpleSandman/UmaMusumeAPI — archived 2025-10-30; REST views over master.mdb tables (useful as a schema/query reference: "Basic/Condensed/Nice" views, stored procs for compatibility).
- noccu/umamusu-translate docs/data-layout — text_data category map for master.mdb.
- umamusu.wiki Lua modules (GitLab umamusume-wiki/lua-modules) — readable query logic for skills/effects/support events over mdb tables.

## Event outcomes (not in mdb)
- GameTora Training Event Helper — https://gametora.com/umamusume/training-event-helper
- Game8 Event Choice Checker — https://game8.co/games/Umamusume-Pretty-Derby/archives/539000
- GameWith scenario event lists (e.g. URA) — https://gamewith.net/uma-musume/70104
- akarindt/UmatoMusume — https://github.com/akarindt/UmatoMusume — MIT, archived 2025-11-13; has a GameTora/Game8 crawler and pre-built JSON (uma events/objectives, support events, career events, races w/ dates). Good starting scraper.
- Torena Sim's `sync:data` pulls the entity catalog (skills, umas, cards), event rewards and skill-hint mappings from GameTora.

## Other APIs/sites
- umapyoi.net API — https://umapyoi.net/ — characters, outfits, music, news (not career data).
- uma.moe, ChronoGenesis — friend/club data.
- GameTora "Import game JSON" exists for collections (implies third-party in-game JSON dumpers exist; not investigated).

## Planning data useful for the planner
- Hidden guaranteed post-race skill hints (sheet): https://docs.google.com/spreadsheets/d/1RnkYfATh3-I9Y_HK_GK7-LEbk1wlvuGDtwDhBaCNZfY
- Spark proc chances (sheet): https://docs.google.com/spreadsheets/d/1mT_uH79lZwEth6qGvjBOvrRKxwfKixr6vfhgzoW1s-U
- Rating/score calculator (sheet): https://docs.google.com/spreadsheets/d/1AAZCVDMiCozDNKte-5JYSm7SWUeVJ0o87i1iDY1bnWM
- Skill Optimizer + rating calculator (Void): https://daftuyda.moe/optimizer
- Race planners: https://uma.guide/agenda-planner , https://uma.pwnation.net , https://kuroiel.github.io/UmaMusumeRacePlanner
- GameTora race scheduler: https://gametora.com/umamusume/race-scheduler
- Full index of community tools: https://rentry.co/uma-resources
