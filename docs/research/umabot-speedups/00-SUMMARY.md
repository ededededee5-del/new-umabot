# Summary: what would speed UmaBot up, ranked

## 1. Room Match "Trainers Cup" removes the wait for Champions Meeting (M9)
- Room Match has a custom mode (Trainers Cup) where you pick track, distance and racecourse freely; empty slots are filled with NPCs. (GameWith Room Match guide)
- Public lobbies are commonly set up to mirror the next Champions Meeting course. (Game8 CM guide)
- Effect: M9's flow (entry → race → result) and its race logic can be tested against any CM course today, instead of "waiting for an event". Still a live run, so it needs the owner's OK per run.

## 2. UmaAi: a ready-made career planner (M6, M8)
- MIT-licensed simulator + hand-written policy + Monte Carlo search + neural-network training pipeline, built to maximise end-of-career score. Some JP high-score records were set with it.
- Branches exist for upcoming Global scenarios: `grandMasters`, `LArc`, `UAF`, `Cook`/`Cook2`, `Legend`.
- Unmaintained since early 2026; JP numbers; weights not confirmed. Needs guard review and a Global calibration pass.
- Effect: M6's planner design is largely done; quality ceiling rises more than M6 shrinks. Grand Masters (next Global scenario, estimated early Dec 2026) gets a head start.

## 3. Run live sessions without the PC needing to stay unlocked (M7, M8)
- Android emulator + ADB: other Global bots (UAT-Global-Server, Umaplay ADB mode) run in an emulator via ADB, leaving the PC free.
- Windows option: `tscon <session> /dest:console` keeps a desktop session rendering after disconnecting RDP (standard RPA/test-automation trick).
- Effect: overnight runs and the 48-hour soak no longer depend on the PC being unlocked.

## 4. Independent Training for parent/legacy runs (M7, M8 scope)
- In-game, on Global for all released scenarios; a run takes ~50 min and continues with the game closed. Cygames says manual training is much stronger, so it's for parents/sparks, not aces.
- Effect: the bot can queue Independent Training for parent farming instead of needing full M8 coverage for every scenario.

## 5. Reading the game's own data (packets) — biggest technical win (APPROVED by owner)
- CarrotJuicer (open source) / CarrotBlender (Global; distributed on the UmaLauncher Discord, https://discord.gg/xd4EbvKBaf) capture the game's decrypted server messages: exact state, event IDs, and per-frame race data (`race_scenario`).
- Requires Hachimi Edge with plugin support (Global build on the same Discord).
- Owner has approved use and accepts that CarrotBlender can't be source-reviewed. Known facts for the record: Hachimi's docs say it is against the game's ToS, and Cygames has said accounts using external tools/mods will be suspended.
- Effect: replaces OCR as the main state source; new scenarios need far fewer recordings; real race traces for sim validation.

## 6. Data and simulators to reuse (M5, M9)
- master.mdb is SQLite; tools: hakuraku `generate_db.py`, rockisch/umamusu-utils, zephyr's mdb notes, SimpleSandman's (archived) API schema.
- Event outcomes are NOT in master.mdb; they come from crowd-sourced sites (GameTora, Game8, GameWith).
- Torena Sim: Global race engine in Rust/WASM (GPL-3.0), deterministic, with a master.mdb + GameTora sync pipeline. Alternative/cross-check for Umalator.

## Other notes
- Icarus: closed-source, obfuscated bot that talks to servers directly. Not useful as a code source for UmaBot (nothing to reuse), but not blocked.
- Umaplay: archived (read-only) 2026-04-24; still usable as reference, no updates coming.
