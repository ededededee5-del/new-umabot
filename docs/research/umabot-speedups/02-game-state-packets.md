# Reading the game's own data (packets)

> Owner decision (2026-11-14): approved. The owner installs Hachimi Edge + CarrotBlender themselves. For the record, Hachimi's docs state it is against the game's ToS (see 08-risks-and-tos.md).

## CNA-Bld/CarrotJuicer (Windows) — https://github.com/CNA-Bld/CarrotJuicer
- Hooks the decryption function in `libnative.dll`; saves decrypted server requests/responses as `.msgpack` files (`…Q.msgpack` requests, `…R.msgpack` responses).
- Inspect with `msgpack2json -di <file>` or Hakuraku's web UI.
- Race packets carry a base64 `race_scenario` field with per-frame, per-character race data.
- Optional `cjedb.json` enables printing event-choice info; reads master.mdb directly with bundled SQLite.
- Note: the original repo targets DMM JP; UmaLauncher notes the original no longer works with current JP and points to forks / Discord builds.
- Android equivalent: CNA-Bld/Riru-CarrotJuicer (Magisk + Riru).

## CarrotBlender (Global) — via UmaLauncher Discord
- UmaLauncher's Global build requires CarrotBlender; it and a Global Hachimi build with plugin support are distributed on the UmaLauncher Discord (https://discord.gg/xd4EbvKBaf), not GitHub. Hachimi Edge Discord: https://discord.gg/BVEt5FcxEn
- Install (per UmaLauncher README): install Hachimi via its installer, copy the DLL into the `hachimi` folder in the game's install dir, add it to `load_libraries` in that folder's `config.json`.
- Guard impact: no public source, so it can't be reviewed. Owner-approved exception; record it in CLAUDE.md and scope it to these game-side files.

## Hachimi Edge — https://hachimi.vyxie.maid.zone/
- Translation/enhancement mod with a plugin system; supports Global Steam on Windows.
- Docs warn it is against the game's ToS.
- Original Hachimi discontinued 2026-01-17; Edge is the maintained fork.
- Android is affected by Google's Sept-2026 platform lock-down (per the Edge site banner).

## UmaLauncher — https://github.com/KevinVG207/UmaLauncher (Global fork listing: qwcan/UmaLauncher)
- Uses CarrotJuicer/CarrotBlender packets for Discord presence, an automatic GameTora event helper, and training-run logs.
- Training logs saved as gzip in `training_logs`; exportable to CSV (format doc linked from project).

## UmamusumeResponseAnalyzer (EtherealAO) — gitee mirror: https://gitee.com/wang-ming97/UmamusumeResponseAnalyzer
- JP packet analyser (GPL-3.0); receives packets from a plugin (`ura-core` or EXNOA-CarrotJuicer) posting to `http://127.0.0.1:4693`.
- UmaAi can read its data directory directly ("urafile" mode) — so if packets are ever adopted, planner wiring is nearly free.

## SSHZ-ORG/hakuraku — https://github.com/SSHZ-ORG/hakuraku
- Web tool; CarrotJuicer page parses captured packets; built-in `race_scenario` parser (RaceDataParser) with a protobuf description.
- `umdb/generate_db.py --db_path <master.mdb> --version <v>` builds its data file from master.mdb (useful even without packets).

## What packets buy
- Exact state per turn (no OCR errors), event IDs, server failure rates.
- Real per-frame race traces from Team Trials/Room Match to validate the race simulator (M9).
- Near-zero recordings needed for new scenarios (M8).
